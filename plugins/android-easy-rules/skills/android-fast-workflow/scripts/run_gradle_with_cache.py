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
import signal
import subprocess
import sys
import time
from urllib.parse import unquote, urlsplit
from uuid import uuid4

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
    KERNEL32.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
    KERNEL32.CreateJobObjectW.restype = wintypes.HANDLE
    KERNEL32.OpenJobObjectW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    KERNEL32.OpenJobObjectW.restype = wintypes.HANDLE
    KERNEL32.SetInformationJobObject.argtypes = (
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
    )
    KERNEL32.SetInformationJobObject.restype = wintypes.BOOL
    KERNEL32.QueryInformationJobObject.argtypes = (
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD, wintypes.LPDWORD,
    )
    KERNEL32.QueryInformationJobObject.restype = wintypes.BOOL
    KERNEL32.GetCurrentProcess.argtypes = ()
    KERNEL32.GetCurrentProcess.restype = wintypes.HANDLE
    KERNEL32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    KERNEL32.AssignProcessToJobObject.restype = wintypes.BOOL
    KERNEL32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
    KERNEL32.TerminateJobObject.restype = wintypes.BOOL


SKIPPED = 75
TIMED_OUT = 124
CANCELLED = 130
GRACEFUL_SHUTDOWN_SECONDS = 5
WAIT_OBJECT_0 = 0
WAIT_ABANDONED = 0x80
WAIT_TIMEOUT = 0x102
JOB_OBJECT_ASSIGN_PROCESS = 0x0001
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION = 1
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
RUN_IN_JOB = "--run-in-owned-job"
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


class JobBasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class JobExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", JobBasicLimits),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class JobAccounting(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_int64),
        ("TotalKernelTime", ctypes.c_int64),
        ("ThisPeriodTotalUserTime", ctypes.c_int64),
        ("ThisPeriodTotalKernelTime", ctypes.c_int64),
        ("TotalPageFaultCount", wintypes.DWORD),
        ("TotalProcesses", wintypes.DWORD),
        ("ActiveProcesses", wintypes.DWORD),
        ("TotalTerminatedProcesses", wintypes.DWORD),
    ]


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


@contextmanager
def build_job():
    name = f"Local\\AndroidEasyRules.CodexGradle.Build.{uuid4().hex}"
    handle = KERNEL32.CreateJobObjectW(None, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # Windows closes this handle if the launcher itself is terminated.
        limits = JobExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not KERNEL32.SetInformationJobObject(
            handle, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION, ctypes.byref(limits), ctypes.sizeof(limits)
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        yield name, handle
    finally:
        KERNEL32.CloseHandle(handle)


def run_in_build_job(name, command):
    # Join the job before spawning Gradle, so even detached descendants belong to this build.
    handle = KERNEL32.OpenJobObjectW(JOB_OBJECT_ASSIGN_PROCESS, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not KERNEL32.AssignProcessToJobObject(handle, KERNEL32.GetCurrentProcess()):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        KERNEL32.CloseHandle(handle)
    return subprocess.call(command)


def job_is_empty(handle):
    accounting = JobAccounting()
    if not KERNEL32.QueryInformationJobObject(
        handle, JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION, ctypes.byref(accounting),
        ctypes.sizeof(accounting), None,
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return accounting.ActiveProcesses == 0


def wait_for_wrapper(child, deadline, is_cancelled):
    while (result := child.poll()) is None:
        if is_cancelled() or (deadline is not None and time.monotonic() >= deadline):
            return None
        # Poll so Python can promptly handle console signals on Windows.
        time.sleep(0.05)
    return result


def wait_for_job(handle, deadline=None, is_cancelled=None):
    while not job_is_empty(handle):
        if (is_cancelled is not None and is_cancelled()) or (
            deadline is not None and time.monotonic() >= deadline
        ):
            return False
        time.sleep(0.05)
    return True


def watch_console_cancellation():
    cancelled = False

    def cancel(_signum, _frame):
        nonlocal cancelled
        cancelled = True

    def is_cancelled():
        return cancelled

    # Keep handling repeated signals through job cleanup and CLI shutdown.
    signal.signal(signal.SIGINT, cancel)
    signal.signal(signal.SIGBREAK, cancel)
    return is_cancelled


def launch_wrapper(wrapper, project, home, arguments, timeout, is_cancelled):
    environment = os.environ.copy()
    environment["GRADLE_USER_HOME"] = str(home)
    gradle_arguments = arguments if "--no-daemon" in arguments else ["--no-daemon", *arguments]
    with build_job() as (name, handle):
        command = [sys.executable, "-B", str(Path(__file__).resolve()), RUN_IN_JOB, name,
                   str(wrapper), *gradle_arguments]
        deadline = None if timeout is None else time.monotonic() + timeout
        with subprocess.Popen(command, cwd=project, env=environment,
                              creationflags=subprocess.CREATE_NEW_PROCESS_GROUP) as child:
            result = wait_for_wrapper(child, deadline, is_cancelled)
            if result is not None:
                # Let Gradle finish normally, with a bound for tools that leave background children.
                cleanup_deadline = time.monotonic() + GRACEFUL_SHUTDOWN_SECONDS
                if deadline is not None:
                    cleanup_deadline = min(cleanup_deadline, deadline)
                if wait_for_job(handle, cleanup_deadline, is_cancelled):
                    return CANCELLED if is_cancelled() else result

            if is_cancelled():
                result = CANCELLED
            elif result is None or (deadline is not None and time.monotonic() >= deadline):
                result = TIMED_OUT
            # The bootstrap may still be starting. Stop it before draining the job.
            child.kill()
            child.wait()
            if not KERNEL32.TerminateJobObject(handle, result):
                raise ctypes.WinError(ctypes.get_last_error())
            wait_for_job(handle)
            if is_cancelled():
                result = CANCELLED
            if result == CANCELLED:
                print("Gradle build cancelled", file=sys.stderr, flush=True)
            elif result == TIMED_OUT:
                print("Gradle build timed out", file=sys.stderr, flush=True)
            return result


def run(project, configuration, arguments, studio_first, timeout, is_cancelled):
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
                    if is_cancelled():
                        return CANCELLED
                    print(f"SELECTED {home}", flush=True)
                    return launch_wrapper(wrapper, project, home, arguments, timeout, is_cancelled)
        return skipped("no available Gradle User Home in the configured pool")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if os.name == "nt" and len(argv) >= 3 and argv[0] == RUN_IN_JOB:
        try:
            return run_in_build_job(argv[1], argv[2:])
        except OSError as error:
            print(f"ERROR {error}", file=sys.stderr)
            return 1
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--studio-first", action="store_true")
    parser.add_argument("--timeout", type=int, metavar="SECONDS", help="build deadline")
    parser.add_argument("gradle_arguments", nargs=argparse.REMAINDER)
    options = parser.parse_args(argv)
    arguments = options.gradle_arguments
    if len(arguments) < 2 or arguments.pop(0) != "--":
        parser.error("give the Gradle arguments after --")
    if os.name != "nt":
        parser.error("this launcher requires Windows")
    if options.timeout is not None and options.timeout <= 0:
        parser.error("--timeout must be a positive number of seconds")
    for arg in arguments:
        if arg in {"--daemon", "--foreground", "--stop", "--continuous", "-t"}:
            parser.error(f"{arg} is incompatible with a one-shot Gradle build using --no-daemon")
    overrides = ("--gradle-user-home", "--project-dir", "--settings-file", "-Dgradle.user.home")
    if any(arg.startswith((*overrides, "-g", "-p", "-c")) for arg in arguments):
        parser.error("pass the project root to the launcher and select Gradle User Home via its pool")
    java_options = ("GRADLE_OPTS", "JAVA_OPTS", "JDK_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS")
    if any("-Dgradle.user.home" in os.environ.get(name, "") for name in java_options):
        parser.error("remove the gradle.user.home JVM override to use the cache pool")
    is_cancelled = watch_console_cancellation()
    try:
        result = run(options.project_root, options.config.resolve(strict=True), arguments,
                     options.studio_first, options.timeout, is_cancelled)
        if is_cancelled():
            # The job and reservations are closed. Avoid resetting console handlers during shutdown.
            os._exit(CANCELLED)
        return result
    except (OSError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
