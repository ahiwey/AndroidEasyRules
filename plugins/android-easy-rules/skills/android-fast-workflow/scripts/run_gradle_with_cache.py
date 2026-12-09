"""Run the project's Windows Gradle Wrapper with an available Gradle User Home."""

import argparse
from contextlib import ExitStack, contextmanager
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

if os.name == "nt":
    import msvcrt

    KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)
    KERNEL32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    KERNEL32.CreateMutexW.restype = wintypes.HANDLE
    KERNEL32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    KERNEL32.WaitForSingleObject.restype = wintypes.DWORD
    KERNEL32.ReleaseMutex.argtypes = (wintypes.HANDLE,)
    KERNEL32.ReleaseMutex.restype = wintypes.BOOL
    KERNEL32.CloseHandle.argtypes = (wintypes.HANDLE,)
    KERNEL32.CloseHandle.restype = wintypes.BOOL


SKIPPED = 75
WAIT_OBJECT_0 = 0
WAIT_ABANDONED = 0x80
WAIT_TIMEOUT = 0x102
DEFAULT_CONFIG = Path.home() / ".android-easy-rules" / "gradle-homes.json"
BUILD_RECEIVED = re.compile(r"Received command: Build\{[^,]+, currentDir=(.*?)\}\.?$")
DAEMON_EVENT = re.compile(
    r"\[org\.gradle\.launcher\.daemon\.server\.[^\]]+\]\s+(.*)$"
)
PROJECT_LOCKS = (
    "buildOutputCleanup/buildOutputCleanup.lock",
    "*/checksums/checksums.lock",
    "*/executionHistory/executionHistory.lock",
    "*/fileHashes/fileHashes.lock",
)


@dataclass(frozen=True)
class DaemonActivity:
    busy: bool | None
    project: Path | None = None


def read_java_processes():
    # Get-Process also works on hosts where querying Win32_Process is restricted.
    command = r"""
        Get-Process -ErrorAction Stop |
            Where-Object { $_.ProcessName -in @('java', 'javaw') } |
            ForEach-Object {
                $processStart = $_.StartTime
                $epoch = if ($processStart) {
                    ([DateTimeOffset]$processStart).ToUnixTimeMilliseconds()
                }
                '{0},{1}' -f $_.Id, $epoch
            }
    """
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True,
        check=True,
        timeout=8,
    )
    processes = {}
    for row in result.stdout.decode("ascii").splitlines():
        pid, started = row.split(",", maxsplit=1)
        processes[int(pid)] = int(started) / 1000 if started else None
    return processes


def read_daemon_activity(log, started):
    try:
        if started is None:
            return DaemonActivity(None)
        info = log.stat()
        # A PID may have been recycled since the daemon wrote this file.
        created = getattr(info, "st_birthtime", info.st_ctime)
        if min(created, info.st_mtime) < started - 2:
            return None
        with log.open("rb") as stream:
            offset = max(0, info.st_size - 256 * 1024)
            stream.seek(offset)
            if offset:
                stream.readline()
            lines = stream.read(256 * 1024).decode("utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return None
    except OSError:
        return DaemonActivity(None)

    activity = DaemonActivity(None)
    for line in lines:
        event = DAEMON_EVENT.search(line)
        if not event:
            continue
        message = event[1]
        received = BUILD_RECEIVED.fullmatch(message)
        if received:
            working_dir = Path(received[1])
            activity = DaemonActivity(True, working_dir if working_dir.is_absolute() else None)
        elif message.startswith("Marking the daemon as busy"):
            activity = DaemonActivity(True, activity.project if activity.busy else None)
        elif message.startswith("Marking the daemon as idle"):
            activity = DaemonActivity(False)
    return activity


def probe_homes(homes, java_processes):
    results = {}
    for home in homes:
        activity = []
        if java_processes:
            try:
                versions = tuple((home / "daemon").iterdir())
            except FileNotFoundError:
                versions = ()
            except OSError:
                results[home] = (DaemonActivity(None),)
                continue
            for version in versions:
                if not version.is_dir():
                    continue
                for pid, started in java_processes.items():
                    log = version / f"daemon-{pid}.out.log"
                    # Check existence first when the process start time is inaccessible.
                    if started is None and not log.is_file():
                        continue
                    state = read_daemon_activity(log, started)
                    if state is not None:
                        activity.append(state)
        results[home] = tuple(activity)
    return results


def read_homes(config):
    with config.open(encoding="utf-8-sig") as stream:
        data = json.load(stream)
    values = data.get("gradle_user_homes") if isinstance(data, dict) else None
    if not isinstance(values, list) or not values or not all(isinstance(v, str) for v in values):
        raise ValueError("gradle_user_homes must be a non-empty list of absolute paths")
    paths = [Path(value) for value in values]
    if not all(path.is_absolute() for path in paths):
        raise ValueError("gradle_user_homes must contain absolute paths")
    return tuple(dict.fromkeys(path.resolve() for path in paths))


def wrapper_distribution(project):
    properties = project / "gradle" / "wrapper" / "gradle-wrapper.properties"
    if not properties.is_file():
        return None
    for line in properties.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.partition("=")
        if separator and key.strip() == "distributionUrl":
            archive = Path(unquote(urlsplit(value.strip().replace(r"\:", ":")).path)).name
            if archive.endswith(".zip"):
                return archive[:-4]
    return None


def has_cached_distribution(home, distribution):
    if distribution is None:
        return False
    archive = home / "wrapper" / "dists" / distribution
    for marker in archive.glob(f"*/{distribution}.zip.ok"):
        if marker.is_file() and any(marker.parent.glob("*/bin/gradle.bat")):
            return True
    return False


@contextmanager
def reserve(kind, path):
    path_key = hashlib.sha256(os.fsencode(os.path.normcase(str(path)))).hexdigest()
    name = f"Local\\AndroidEasyRules.CodexGradle.{kind}.{path_key}"
    handle = KERNEL32.CreateMutexW(None, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        result = KERNEL32.WaitForSingleObject(handle, 0)
        if result == WAIT_TIMEOUT:
            yield False
            return
        if result not in {WAIT_OBJECT_0, WAIT_ABANDONED}:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield True
        finally:
            KERNEL32.ReleaseMutex(handle)
    finally:
        KERNEL32.CloseHandle(handle)


def gradle_holds_lock(path):
    try:
        stream = path.open("r+b")
    except FileNotFoundError:
        return False
    except PermissionError:
        return True

    with stream:
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            if error.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                raise
            return True
        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        return False


def project_cache_busy(project):
    cache = project / ".gradle"
    for pattern in PROJECT_LOCKS:
        for path in cache.glob(pattern):
            if gradle_holds_lock(path):
                return True
    return False


def busy_in_project(activity, project):
    return (
        activity.busy is True
        and activity.project is not None
        and activity.project.resolve().is_relative_to(project)
    )


def skipped(reason):
    print(f"SKIPPED {reason}", flush=True)
    return SKIPPED


def launch_wrapper(wrapper, project, home, arguments):
    environment = os.environ.copy()
    environment["GRADLE_USER_HOME"] = str(home)
    with subprocess.Popen([str(wrapper), *arguments], cwd=project, env=environment) as child:
        interrupted = False
        while True:
            try:
                exit_code = child.wait()
                return 130 if interrupted else exit_code
            except KeyboardInterrupt:
                # The console also signals the wrapper. Retain both locks until it exits.
                interrupted = True


def run(project, configuration, arguments, studio_first):
    project = project.resolve(strict=True)
    wrapper = project / "gradlew.bat"
    if not wrapper.is_file():
        raise ValueError("project root must contain gradlew.bat")

    homes = read_homes(configuration)
    inherited = os.environ.get("GRADLE_USER_HOME")
    preferred = Path(inherited).resolve() if inherited else (Path.home() / ".gradle").resolve()
    default = (Path.home() / ".gradle").resolve()
    observed = tuple(dict.fromkeys((*homes, preferred, default)))
    distribution = wrapper_distribution(project)
    ordered = sorted(
        homes, key=lambda home: (not has_cached_distribution(home, distribution), home != preferred)
    )

    with reserve("project", project) as project_lock:
        if not project_lock or project_cache_busy(project):
            return skipped("another build is using this project")
        try:
            activity = probe_homes(observed, read_java_processes())
        except (OSError, ValueError, subprocess.SubprocessError):
            return skipped("could not determine which Gradle caches are available")

        daemons = tuple(daemon for states in activity.values() for daemon in states)
        if any(busy_in_project(daemon, project) for daemon in daemons):
            return skipped("another build is using this project")
        if studio_first and any(daemon.busy is not False for daemon in daemons):
            return skipped("another Gradle build is active or its status is unknown")

        with ExitStack() as reservations:
            if studio_first:
                for home in sorted(homes):
                    if not reservations.enter_context(reserve("home", home)):
                        return skipped("another Codex build has reserved a Gradle User Home")

            for home in ordered:
                if not home.is_dir() or any(daemon.busy is not False for daemon in activity[home]):
                    continue
                with ExitStack() as candidate:
                    if not studio_first and not candidate.enter_context(reserve("home", home)):
                        continue
                    if project_cache_busy(project):
                        return skipped("another build is using this project")
                    print(f"SELECTED {home}", flush=True)
                    return launch_wrapper(wrapper, project, home, arguments)
        return skipped("no available Gradle User Home in the configured pool")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--studio-first", action="store_true")
    parser.add_argument("gradle_arguments", nargs=argparse.REMAINDER)
    options = parser.parse_args(argv)
    arguments = options.gradle_arguments
    if len(arguments) < 2 or arguments.pop(0) != "--":
        parser.error("give the Gradle arguments after --")
    if os.name != "nt":
        parser.error("this launcher requires Windows")
    overrides = ("--gradle-user-home", "--project-dir", "--settings-file", "-Dgradle.user.home")
    if any(arg.startswith((*overrides, "-g", "-p", "-c")) for arg in arguments):
        parser.error("pass the project root to the launcher and select Gradle User Home via its pool")
    java_options = ("GRADLE_OPTS", "JAVA_OPTS", "JDK_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS")
    if any("-Dgradle.user.home" in os.environ.get(name, "") for name in java_options):
        parser.error("remove the gradle.user.home JVM override to use the cache pool")
    try:
        return run(options.project_root, options.config.resolve(strict=True), arguments,
                   options.studio_first)
    except (OSError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
