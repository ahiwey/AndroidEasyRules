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
TESTDOCS = Path(__file__).resolve().parents[5] / "testdocs" / f"{datetime.now():%Y-%m-%d}-gradle-cache-selection"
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
import subprocess
import sys
import time

def wait_for_marker(marker):
    deadline = time.monotonic() + 15
    while not marker.exists() and time.monotonic() < deadline:
        time.sleep(0.03)
    if not marker.exists():
        sys.exit(98)

started = Path(os.environ["TEST_BUILD_STARTED"])
pending = started.with_suffix(".tmp")
pending.write_text(
    json.dumps({"home": os.environ["GRADLE_USER_HOME"], "args": sys.argv[1:]}),
    encoding="utf-8",
)
pending.replace(started)
lock_file = os.environ.get("TEST_BUILD_LOCK")
if lock_file:
    locked = Path(os.environ["TEST_BUILD_LOCKED"])
    subprocess.Popen(
        [sys.executable, "-B", os.environ["TEST_LOCK_RUNNER"], lock_file,
         str(locked), os.environ["TEST_BUILD_UNLOCK"]],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.DETACHED_PROCESS,
    )
    wait_for_marker(locked)
release = os.environ.get("TEST_BUILD_RELEASE")
if release:
    wait_for_marker(Path(release))
if lock_file:
    Path(os.environ["TEST_BUILD_EXITING"]).touch()
sys.exit(int(os.environ["TEST_BUILD_EXIT"]))
"""

FAKE_LOCK_HOLDER = """\
import errno
import msvcrt
from pathlib import Path
import sys
import time

with Path(sys.argv[1]).open("r+b") as lock:
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError as error:
        if error.errno in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
            sys.exit(73)
        raise
    if len(sys.argv) > 2:
        ready, release = map(Path, sys.argv[2:])
        ready.touch()
        deadline = time.monotonic() + 15
        while not release.exists() and time.monotonic() < deadline:
            time.sleep(0.03)
        if not release.exists():
            sys.exit(98)
    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
"""

# The test runner may not have a console. A private hidden console lets the driver
# broadcast Ctrl+C safely or send Ctrl+Break to the launcher's process group.
RUN_IN_CONSOLE = """\
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

request = Path(sys.argv[1])
event = getattr(signal, sys.argv[2])
flags = subprocess.CREATE_NEW_PROCESS_GROUP if event == signal.CTRL_BREAK_EVENT else 0
with subprocess.Popen(sys.argv[3:], creationflags=flags) as launcher:
    while launcher.poll() is None and not request.exists():
        time.sleep(0.03)
    if event == signal.CTRL_C_EVENT:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
    group = launcher.pid if event == signal.CTRL_BREAK_EVENT else 0
    for _ in range(5):
        if launcher.poll() is not None:
            break
        try:
            os.kill(group, event)
        except OSError:
            if launcher.poll() is None:
                raise
            break
        time.sleep(0.01)
    sys.exit(launcher.wait())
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
        self.lock_runner = self.root / "hold_gradle_lock.py"
        self.lock_runner.write_text(FAKE_LOCK_HOLDER, encoding="utf-8")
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

    def start_build(self, label, *, project=None, hold=False, exit_code=0, studio_first=False,
                    lock_file=None, timeout=None, console_event=None, gradle_arguments=(TASK,)):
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
        if lock_file is not None:
            unlocked = self.root / f"{label}.unlock"
            env.update(
                TEST_BUILD_LOCK=str(lock_file),
                TEST_BUILD_LOCKED=str(self.root / f"{label}.locked"),
                TEST_BUILD_UNLOCK=str(unlocked),
                TEST_BUILD_EXITING=str(self.root / f"{label}.exiting"),
                TEST_LOCK_RUNNER=str(self.lock_runner),
            )
            self.releases.append(unlocked)
        args = [
            sys.executable, "-B", "-c", RUN_LAUNCHER, str(LAUNCHER),
            "--project-root", str(project or self.project), "--config", str(self.config),
        ]
        if studio_first:
            args.append("--studio-first")
        if timeout is not None:
            args.extend(["--timeout", str(timeout)])
        args.extend(["--", *gradle_arguments])
        console = {}
        if console_event is not None:
            request = self.root / f"{label}.interrupt"
            args = [sys.executable, "-B", "-c", RUN_IN_CONSOLE, str(request), console_event, *args]
            startup = subprocess.STARTUPINFO()
            startup.dwFlags = subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = subprocess.SW_HIDE
            console = dict(creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=startup)
        process = subprocess.Popen(
            args, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace", **console,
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
                self.fail(f"Process exited before creating {started.name} ({process.returncode})\n{output}")
            time.sleep(0.03)
        self.fail(f"Timed out waiting for {started.name}")

    def assert_build(self, process, started, home, *, exit_code=0):
        output, _ = process.communicate(timeout=10)
        self.assertEqual(process.returncode, exit_code, output)
        self.assertIn("SELECTED", output)
        self.assertEqual(json.loads(started.read_text(encoding="utf-8")), {
            "home": str(home),
            "args": ["--no-daemon", TASK],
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

    @staticmethod
    def create_project_lock(project):
        lock_file = project / ".gradle" / DAEMON_VERSION / "fileHashes" / "fileHashes.lock"
        lock_file.parent.mkdir(parents=True, exist_ok=True)
        lock_file.write_bytes(b"\0")
        return lock_file

    def assert_independent_lock_probe(self, lock_file, *, busy=False, wait_seconds=0):
        deadline = time.monotonic() + wait_seconds
        while True:
            probe = subprocess.run(
                [sys.executable, "-B", str(self.lock_runner), str(lock_file)],
                capture_output=True, text=True, timeout=5,
            )
            if busy or probe.returncode != 73 or time.monotonic() >= deadline:
                self.assertEqual(probe.returncode, 73 if busy else 0, probe.stderr)
                return
            time.sleep(0.03)

    def start_external_lock_holder(self, lock_file):
        ready = self.root / "external.locked"
        release = self.root / "external.unlock"
        self.releases.append(release)
        process = subprocess.Popen(
            [sys.executable, "-B", str(self.lock_runner), str(lock_file), str(ready), str(release)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
        )
        self.processes.append(process)
        self.wait_for_child_start(process, ready)
        return process

    def test_success_and_failure_wait_for_detached_descendant_to_release_lock(self):
        lock_file = self.create_project_lock(self.project)
        for exit_code in (0, 19):
            with self.subTest(exit_code=exit_code):
                label = f"exit-{exit_code}"
                process, started, _ = self.start_build(label, exit_code=exit_code, lock_file=lock_file)
                self.wait_for_child_start(process, self.root / f"{label}.exiting")
                with self.assertRaises(subprocess.TimeoutExpired):
                    process.wait(timeout=0.4)
                self.assert_independent_lock_probe(lock_file, busy=True)
                (self.root / f"{label}.unlock").touch()
                self.assert_build(process, started, self.homes[0], exit_code=exit_code)
                self.assert_independent_lock_probe(lock_file)

    def test_wrapper_exit_bounds_cleanup_of_a_lingering_descendant(self):
        lock_file = self.create_project_lock(self.project)
        process, started, _ = self.start_build("lingering", exit_code=19, lock_file=lock_file)
        self.wait_for_child_start(process, self.root / "lingering.exiting")
        self.assert_independent_lock_probe(lock_file, busy=True)
        self.assert_build(process, started, self.homes[0], exit_code=19)
        self.assert_independent_lock_probe(lock_file)

    def test_timeout_releases_owned_lock_and_leaves_external_build_running(self):
        lock_file = self.create_project_lock(self.project)
        studio_lock = self.create_project_lock(self.other_project)
        studio = self.start_external_lock_holder(studio_lock)
        self.write_daemon_log(self.homes[0], studio.pid, self.other_project)

        process, _, _ = self.start_build("timeout", hold=True, lock_file=lock_file, timeout=5)
        self.wait_for_child_start(process, self.root / "timeout.locked")
        self.assert_independent_lock_probe(lock_file, busy=True)
        output, _ = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 124, output)
        self.assert_independent_lock_probe(lock_file)

        retry, retry_started, _ = self.start_build("timeout-retry")
        self.assert_build(retry, retry_started, self.homes[1])
        other, other_started, _ = self.start_build("studio-project", project=self.other_project)
        self.assert_skipped(other, other_started)
        self.assertIsNone(studio.poll())
        self.assert_independent_lock_probe(studio_lock, busy=True)

    def test_timeout_applies_to_a_detached_descendant_after_wrapper_exit(self):
        lock_file = self.create_project_lock(self.project)
        label = "shutdown-timeout"
        process, started, _ = self.start_build(label, exit_code=19, lock_file=lock_file, timeout=4)
        self.wait_for_child_start(process, self.root / f"{label}.exiting")
        with self.assertRaises(subprocess.TimeoutExpired):
            process.wait(timeout=0.4)
        self.assert_independent_lock_probe(lock_file, busy=True)
        self.assert_build(process, started, self.homes[0], exit_code=124)
        self.assert_independent_lock_probe(lock_file)

    def test_console_interrupts_release_detached_descendant_lock(self):
        lock_file = self.create_project_lock(self.project)
        for event in ("CTRL_C_EVENT", "CTRL_BREAK_EVENT"):
            with self.subTest(event=event):
                process, _, _ = self.start_build(event, hold=True, lock_file=lock_file, console_event=event)
                self.wait_for_child_start(process, self.root / f"{event}.locked")
                self.assert_independent_lock_probe(lock_file, busy=True)
                (self.root / f"{event}.interrupt").touch()
                output, _ = process.communicate(timeout=10)
                self.assertEqual(process.returncode, 130, output)
                self.assertIn("Gradle build cancelled", output)
                self.assert_independent_lock_probe(lock_file)

    def test_forcibly_stopping_launcher_releases_detached_descendant_lock(self):
        lock_file = self.create_project_lock(self.project)
        process, _, _ = self.start_build("terminated", hold=True, lock_file=lock_file)
        self.wait_for_child_start(process, self.root / "terminated.locked")
        self.assert_independent_lock_probe(lock_file, busy=True)
        process.kill()
        process.communicate(timeout=5)
        self.assert_independent_lock_probe(lock_file, wait_seconds=3)

    def test_rejects_gradle_flags_that_bypass_build_ownership(self):
        for flag in ("--daemon", "--stop", "--foreground"):
            with self.subTest(flag=flag):
                process, started, _ = self.start_build("unsupported", gradle_arguments=(flag, TASK))
                output, _ = process.communicate(timeout=5)
                self.assertEqual(process.returncode, 2, output)
                self.assertIn(flag, output)
                self.assertFalse(started.exists(), output)


if __name__ == "__main__":
    unittest.main()
