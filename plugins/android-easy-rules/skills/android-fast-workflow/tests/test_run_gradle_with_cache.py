from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest


LAUNCHER = Path(__file__).resolve().parents[1] / "scripts" / "run_gradle_with_cache.py"
TESTDOCS = Path(__file__).resolve().parents[5] / "testdocs" / "2026-12-07-gradle-cache-selection"
TASK = ":app:compileDebugKotlin"
DAEMON_VERSION = "8.7"
WRAPPER_URL = r"https\://services.gradle.org/distributions/gradle-8.7-bin.zip"

RUN_LAUNCHER = """\
import importlib.util
import json
import os
import sys

spec = importlib.util.spec_from_file_location("run_gradle_with_cache", sys.argv[1])
launcher = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = launcher
spec.loader.exec_module(launcher)
launcher.read_java_processes = lambda: {
    int(pid): started
    for pid, started in json.loads(os.environ["TEST_JAVA_PROCESSES"]).items()
}
sys.exit(launcher.main(sys.argv[2:]))
"""

FAKE_BUILD = """\
import json
import os
from pathlib import Path
import sys
import time

started = Path(os.environ["TEST_BUILD_STARTED"])
pending = started.with_suffix(".tmp")
pending.write_text(
    json.dumps({"home": os.environ["GRADLE_USER_HOME"], "args": sys.argv[1:]}),
    encoding="utf-8",
)
pending.replace(started)
release = os.environ.get("TEST_BUILD_RELEASE")
if release:
    deadline = time.monotonic() + 15
    while not Path(release).exists() and time.monotonic() < deadline:
        time.sleep(0.03)
    if not Path(release).exists():
        sys.exit(98)
sys.exit(int(os.environ["TEST_BUILD_EXIT"]))
"""


@unittest.skipUnless(os.name == "nt", "Exercises Windows Gradle Wrapper and process locks")
class CacheRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not TESTDOCS.exists():
            TESTDOCS.mkdir(parents=True)
            cls.addClassCleanup(cls.remove_artifact_directory_if_empty)

    @staticmethod
    def remove_artifact_directory_if_empty():
        if TESTDOCS.is_dir() and not any(TESTDOCS.iterdir()):
            TESTDOCS.rmdir()

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="launcher-", dir=TESTDOCS)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(self.finish_child_processes)
        self.processes = []
        self.releases = []
        self.homes = [
            self.root / name for name in ("Gradle", "Gradle02", "Gradle03", "Gradle04", "Gradle05")
        ]
        for home in self.homes:
            home.mkdir()
        self.store_warm_distribution(self.homes[0])
        self.store_warm_distribution(self.homes[1])
        self.project = self.create_project("first project")
        self.other_project = self.create_project("other project")
        self.config = self.root / "gradle-homes.json"
        self.config.write_text(
            json.dumps({"gradle_user_homes": [str(home) for home in self.homes]}),
            encoding="utf-8",
        )
        self.runner = self.root / "simulate_build.py"
        self.runner.write_text(FAKE_BUILD, encoding="utf-8")
        self.java_processes = {}

    def create_project(self, name):
        project = self.root / name
        wrapper = project / "gradle" / "wrapper"
        wrapper.mkdir(parents=True)
        (wrapper / "gradle-wrapper.properties").write_text(
            f"distributionUrl={WRAPPER_URL}\n", encoding="utf-8"
        )
        (project / "gradlew.bat").write_text(
            '@echo off\n"%TEST_PYTHON%" -B "%TEST_BUILD_RUNNER%" %*\nexit /b %ERRORLEVEL%\n',
            encoding="ascii",
        )
        return project

    @staticmethod
    def store_warm_distribution(home):
        dist = home / "wrapper" / "dists" / "gradle-8.7-bin" / "bhs2wmbdwecv87pi65oeuq5iu"
        bin_dir = dist / "gradle-8.7" / "bin"
        bin_dir.mkdir(parents=True)
        (bin_dir / "gradle.bat").touch()
        (dist / "gradle-8.7-bin.zip.ok").touch()

    def write_daemon_log(self, home, pid, project, *, idle=False, stale=False):
        log = home / "daemon" / DAEMON_VERSION / f"daemon-{pid}.out.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
        logger = "org.gradle.launcher.daemon.server"
        lines = [
            f"{stamp} [INFO] [{logger}.DefaultIncomingConnectionHandler] Received command: "
            f"Build{{id=65dedc14-c9f8-4bac-b9fe-a4aa000ebb6f, currentDir={project}}}.",
            f"{stamp} [INFO] [{logger}.DaemonRegistryUpdater] Marking the daemon as busy, address: stub",
        ]
        if idle:
            lines.append(
                f"{stamp} [INFO] [{logger}.DaemonRegistryUpdater] Marking the daemon as idle, address: stub"
            )
        log.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.java_processes[pid] = time.time() + 120 if stale else time.time() - 30

    def start_build(self, label, *, project=None, hold=False, exit_code=0, studio_first=False):
        started = self.root / f"{label}.json"
        release = self.root / f"{label}.release"
        env = dict(os.environ)
        env.pop("TEST_BUILD_RELEASE", None)
        env.update(
            GRADLE_USER_HOME=str(self.homes[0]),
            TEST_JAVA_PROCESSES=json.dumps(self.java_processes),
            TEST_PYTHON=sys.executable,
            TEST_BUILD_RUNNER=str(self.runner),
            TEST_BUILD_STARTED=str(started),
            TEST_BUILD_EXIT=str(exit_code),
        )
        if hold:
            env["TEST_BUILD_RELEASE"] = str(release)
            self.releases.append(release)
        args = [
            sys.executable, "-B", "-c", RUN_LAUNCHER, str(LAUNCHER),
            "--project-root", str(project or self.project), "--config", str(self.config),
        ]
        if studio_first:
            args.append("--studio-first")
        args.extend(["--", TASK])
        process = subprocess.Popen(
            args, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace",
        )
        self.processes.append(process)
        return process, started, release

    def finish_child_processes(self):
        for release in self.releases:
            release.touch()
        for process in self.processes:
            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()

    def wait_for_child_start(self, process, started):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if started.exists():
                return
            if process.poll() is not None:
                output, _ = process.communicate()
                self.fail(f"Build exited before invoking the wrapper ({process.returncode})\n{output}")
            time.sleep(0.03)
        self.fail("Timed out waiting for the fake Gradle wrapper")

    def assert_build(self, process, started, home, *, exit_code=0):
        output, _ = process.communicate(timeout=10)
        self.assertEqual(process.returncode, exit_code, output)
        self.assertIn("SELECTED", output)
        self.assertEqual(json.loads(started.read_text(encoding="utf-8")), {
            "home": str(home),
            "args": [TASK],
        })

    def assert_skipped(self, process, started):
        output, _ = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 75, output)
        self.assertIn("SKIPPED", output)
        self.assertFalse(started.exists(), output)

    def test_prefers_existing_default_distribution_and_skips_live_busy_home(self):
        process, started, _ = self.start_build("default")
        self.assert_build(process, started, self.homes[0])
        self.write_daemon_log(self.homes[0], 43000, self.other_project)
        process, started, _ = self.start_build("switched")
        self.assert_build(process, started, self.homes[1])

    def test_prefers_a_warm_distribution_over_an_empty_default_home(self):
        self.config.write_text(
            json.dumps({"gradle_user_homes": [str(self.homes[2]), str(self.homes[1])]}),
            encoding="utf-8",
        )
        process, started, _ = self.start_build("warm")
        self.assert_build(process, started, self.homes[1])

    def test_live_idle_and_stale_busy_logs_do_not_block_home(self):
        self.write_daemon_log(self.homes[0], 43000, self.project, idle=True)
        self.write_daemon_log(self.homes[0], 43001, self.project, stale=True)
        process, started, _ = self.start_build("idle")
        self.assert_build(process, started, self.homes[0])

    def test_concurrent_launchers_hold_distinct_homes_and_share_project_lock(self):
        first, first_started, release = self.start_build("first", hold=True)
        self.wait_for_child_start(first, first_started)
        same_project, same_started, _ = self.start_build("same-project")
        self.assert_skipped(same_project, same_started)
        second, second_started, _ = self.start_build("second", project=self.other_project)
        self.assert_build(second, second_started, self.homes[1])
        release.touch()
        self.assert_build(first, first_started, self.homes[0])

    def test_external_same_project_build_skips_despite_free_homes(self):
        self.write_daemon_log(self.homes[0], 43000, self.project)
        process, started, _ = self.start_build("same-project-external")
        self.assert_skipped(process, started)

    def test_all_five_busy_skip_without_invoking_gradle(self):
        for pid, home in enumerate(self.homes, start=43000):
            self.write_daemon_log(home, pid, self.other_project)
        process, started, _ = self.start_build("all-busy")
        self.assert_skipped(process, started)

    def test_explicit_studio_priority_skips_a_different_project_build(self):
        self.write_daemon_log(self.homes[0], 43000, self.other_project)
        process, started, _ = self.start_build("studio-first", studio_first=True)
        self.assert_skipped(process, started)

    def test_failed_child_releases_home_and_project_reservations(self):
        failed, failed_started, _ = self.start_build("failed", exit_code=19)
        self.assert_build(failed, failed_started, self.homes[0], exit_code=19)
        retry, retry_started, _ = self.start_build("retry")
        self.assert_build(retry, retry_started, self.homes[0])


if __name__ == "__main__":
    unittest.main()
