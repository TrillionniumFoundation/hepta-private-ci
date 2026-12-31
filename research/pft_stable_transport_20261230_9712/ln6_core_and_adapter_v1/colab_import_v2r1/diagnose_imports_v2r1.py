#!/usr/bin/env python3
"""Import-only v2: fixed normal startup flags/environment; no SDK calls."""
import hashlib
import importlib
import json
import os
import re
import resource
import signal
import sys
import time

SDK = "/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv"
SITE = SDK + "/lib/python3.14/site-packages"
RELEASE = "/home/qian-qi/.hepta-colab-releases/current-contract-control-stage-cpu600-9356-v1"
EXPECTED_HOME = "/home/qian-qi"
REMOVED_NAMES = frozenset(("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "__PYVENV_LAUNCHER__"))
TARGETS = (
    ("colab_cli.client", SITE + "/colab_cli/client.py"),
    ("google.auth.transport.requests", SITE + "/google/auth/transport/requests.py"),
)
PINS = {
    SITE + "/colab_cli/client.py": (11772, "7081d2c9decbc9a4cafb4ab89202c7e7a644f72bd74a7e846bffce5344839a06"),
    SITE + "/colab_cli/auth.py": (14145, "e1afbd014ed5cd660186cb5a7a5016592eca4964500054bbabf3b89f20d7dc74"),
    SITE + "/colab_cli/consumption.py": (2179, "b6e936db0ddd6e4c31ef7b516c456be7549c34394a70a3d1356b679ec168a594"),
    SITE + "/colab_cli/utils.py": (3590, "09e164e731e19353b735e40074e072a4f5711d8736d50c2087066857b450c857"),
    SITE + "/google/auth/transport/requests.py": (31807, "eae46f3e87edce8ff85fb533316dcce7c4ac9cc36e27650a55cbf83b9c91bc86"),
}
SECRET_ROOTS = (
    "/home/qian-qi/.local/state",
    "/home/qian-qi/.config",
    "/home/qian-qi/.local/share/keyrings",
    "/home/qian-qi/.colab-cli-oauth-config.json",
    "/home/qian-qi/.netrc",
)
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\Z")
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
MUTATIONS = frozenset({
    "os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.link", "os.symlink",
    "os.chmod", "os.chown", "os.truncate", "os.utime", "os.setxattr",
    "os.removexattr", "shutil.copyfile", "shutil.copymode", "shutil.copystat",
})

class DiagnosticBlocked(PermissionError):
    pass

class IdentityFailure(RuntimeError):
    pass

class BudgetExceeded(TimeoutError):
    pass

def alarm_handler(signum, frame):
    raise BudgetExceeded("diagnostic_budget")

def normalized(path):
    if not isinstance(path, (str, bytes, os.PathLike)):
        raise DiagnosticBlocked("diagnostic_open")
    value = os.path.abspath(os.fsdecode(path))
    return value, os.path.realpath(value)

def make_guard():
    roots = list(SECRET_ROOTS)
    for key in ("GOOGLE_APPLICATION_CREDENTIALS", "CLOUDSDK_CONFIG"):
        value = os.environ.get(key)
        if value:
            roots.append(value)
    private = set()
    for path in roots:
        private.update(normalized(path))
    def guard(event, args):
        if event.startswith("socket.") or event.startswith("subprocess."):
            raise DiagnosticBlocked("diagnostic_network_or_process")
        if event == "os.system" or event.startswith(("os.exec", "os.spawn", "os.posix_spawn", "os.fork")):
            raise DiagnosticBlocked("diagnostic_process")
        if event in MUTATIONS:
            raise DiagnosticBlocked("diagnostic_mutation")
        if event == "open":
            path = args[0]
            mode = args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 and isinstance(args[2], int) else 0
            if flags & WRITE_FLAGS or isinstance(mode, str) and any(c in mode for c in "wax+"):
                raise DiagnosticBlocked("diagnostic_write")
            candidates = normalized(path)
            if any(p == root or p.startswith(root + os.sep) for p in candidates for root in private):
                raise DiagnosticBlocked("diagnostic_private_read")
    return guard

def verify_pins():
    for path, (size, digest) in PINS.items():
        with open(path, "rb") as stream:
            data = stream.read(size + 1)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise IdentityFailure("diagnostic_source_identity")

def safe_exception(exc):
    pending, seen, chain = [exc], set(), []
    while pending and len(chain) < 8:
        current = pending.pop(0)
        if id(current) in seen:
            continue
        seen.add(id(current))
        typ = type(current).__name__
        if len(typ) > 80 or not NAME.fullmatch(typ):
            typ = "OtherException"
        item = {"type": typ}
        if isinstance(current, ModuleNotFoundError):
            name = current.name
            if isinstance(name, str) and len(name) <= 192 and NAME.fullmatch(name):
                item["missing_module"] = name
        chain.append(item)
        for related in (current.__cause__, current.__context__):
            if isinstance(related, BaseException) and id(related) not in seen:
                pending.append(related)
    return chain

def main():
    started = time.monotonic()
    rows = [{"module": name, "status": "not_attempted"} for name, _ in TARGETS]
    terminal = {"schema": "pft.colab.import-only-diagnostic.v2", "results": rows,
                "normal_flags_verified": False, "environment_verified": False,
                "release_path_inserted": False}
    launcher_started_ns = None
    saved_out, saved_err, nullfd = None, None, None
    before = after = False
    rc = 2
    try:
        if (sys.version_info[:3] != (3, 14, 4) or sys.prefix != SDK
                or not sys.flags.isolated or not sys.dont_write_bytecode
                or sys._xoptions.get("pycache_prefix") != "/dev/null"):
            raise IdentityFailure("diagnostic_interpreter")
        terminal["normal_flags_verified"] = True
        if (os.environ.get("HOME") != EXPECTED_HOME
                or any(k.startswith(("PYTHON", "DYLD_")) or k in REMOVED_NAMES for k in os.environ)
                or len(sys.argv) != 2 or not sys.argv[1].isascii() or not sys.argv[1].isdigit()
                or len(sys.argv[1]) > 20):
            raise IdentityFailure("diagnostic_environment")
        launcher_started_ns = int(sys.argv[1])
        if not 0 <= launcher_started_ns <= time.monotonic_ns():
            raise IdentityFailure("diagnostic_launcher_time")
        terminal["environment_verified"] = True
        resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        allowed = os.sched_getaffinity(0)
        if not allowed:
            raise IdentityFailure("diagnostic_affinity")
        os.sched_setaffinity(0, {min(allowed)})
        signal.signal(signal.SIGALRM, alarm_handler)
        signal.signal(signal.SIGXCPU, alarm_handler)
        signal.setitimer(signal.ITIMER_REAL, 30.0)
        saved_out, saved_err = os.dup(1), os.dup(2)
        nullfd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(nullfd, 1)
        os.dup2(nullfd, 2)
        sys.addaudithook(make_guard())
        verify_pins()
        before = True
        sys.path.insert(0, RELEASE)
        terminal["release_path_inserted"] = sys.path[0] == RELEASE
        for row, (name, expected_path) in zip(rows, TARGETS):
            row["status"] = "attempted"
            try:
                module = importlib.import_module(name)
                actual_path = getattr(module, "__file__", None)
                if not isinstance(actual_path, str) or os.path.realpath(actual_path) != os.path.realpath(expected_path):
                    raise IdentityFailure("diagnostic_module_origin")
                row["status"] = "imported"
            except BaseException as exc:
                row["status"] = "failed"
                row["exception_chain"] = safe_exception(exc)
                if isinstance(exc, (BudgetExceeded, IdentityFailure)):
                    break
        verify_pins()
        after = True
        rc = 0 if all(row["status"] in ("imported", "failed") for row in rows) else 2
    except BaseException as exc:
        terminal["setup_or_final_exception_chain"] = safe_exception(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if saved_out is not None:
            os.dup2(saved_out, 1)
            os.close(saved_out)
        if saved_err is not None:
            os.dup2(saved_err, 2)
            os.close(saved_err)
        if nullfd is not None:
            os.close(nullfd)
        terminal["source_before_verified"] = before
        terminal["source_after_verified"] = after
        terminal["elapsed_seconds"] = time.monotonic() - started
        terminal["sanitizer_body_to_final_elapsed_seconds"] = (None if launcher_started_ns is None
            else (time.monotonic_ns() - launcher_started_ns) / 1_000_000_000)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        terminal["process_user_cpu_seconds"] = usage.ru_utime
        terminal["process_system_cpu_seconds"] = usage.ru_stime
        terminal["process_peak_rss_kib_linux"] = usage.ru_maxrss
        print(json.dumps(terminal, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)
    return rc

if __name__ == "__main__":
    raise SystemExit(main())
