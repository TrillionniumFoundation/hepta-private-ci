"""One read-only complete scan of the original account provisioning namespace."""
import sys
import time
START = time.monotonic()
import fcntl
import hashlib
import types
import json
import os
from pathlib import Path
import re
import resource
import stat

class AuthFailure(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)

class BootstrapError(Exception):
    def __init__(self, code):
        self.code = code

def _open_status_parent(path: str) -> tuple[int, str]:
    """Open a private, owned parent through symlink-free directory descriptors."""
    if not isinstance(path, str) or not path.startswith("/") or len(path) > 4096:
        raise AuthFailure("AUTH_STATUS_PATH_UNSAFE")
    parts = path.split("/")[1:]
    if not parts or any(part in ("", ".", "..") for part in parts):
        raise AuthFailure("AUTH_STATUS_PATH_UNSAFE")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    uid = os.getuid()
    fd = os.open("/", flags)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            if info.st_uid not in (0, uid) or info.st_mode & 0o022:
                raise AuthFailure("AUTH_STATUS_PATH_UNSAFE")
        parent = os.fstat(fd)
        if parent.st_uid != uid or parent.st_mode & 0o022:
            raise AuthFailure("AUTH_STATUS_PATH_UNSAFE")
        try:
            target = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            target = None
        if target and (
            not stat.S_ISREG(target.st_mode)
            or target.st_uid != uid
            or target.st_nlink != 1
        ):
            raise AuthFailure("AUTH_STATUS_PATH_UNSAFE")
        return fd, parts[-1]
    except BaseException:
        os.close(fd)
        raise

SAFE_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")

class ReadOnlyPathRules:
    def path(self, key):
        if not isinstance(key, str) or not SAFE_KEY.fullmatch(key):
            raise BootstrapError("INVALID_REQUEST_KEY")
        return self.provision / (hashlib.sha256(key.encode()).hexdigest() + ".json")

ROOT = Path("/home/qian-qi/.local/state/hepta-colab/bootstrap")
KEY = "hc-06e549192a4c00ca4cd96a15ab2391a7ededec2d"
ENDPOINT = "m-s-use1d6-14lsulpxm57f4"
PINS = {
    "/home/qian-qi/.hepta-colab-releases/readiness-diagnostics-control-29c21622-v2/manage_colab.py": {
        "bytes": 68749,
        "sha256": "fc8976def311ee9a5cbee4b8ba6522ccd3d8a4715fdb40e8c5dcf372ba341053"
    },
    "/home/qian-qi/.hepta-colab-releases/readiness-diagnostics-control-29c21622-v2/authorize_colab.py": {
        "bytes": 17919,
        "sha256": "2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9"
    }
}
MANAGER = "/home/qian-qi/.hepta-colab-releases/readiness-diagnostics-control-29c21622-v2/manage_colab.py"
AUTHORIZE = "/home/qian-qi/.hepta-colab-releases/readiness-diagnostics-control-29c21622-v2/authorize_colab.py"
HELPER = "pinned_stdin/provision_history_scan.py"
RESULT = {"schema": "hepta.colab.account-history-readonly.v2", "complete": False,
          "first_error": None, "late_errors": [], "provider_calls": 0,
          "installed_changes": 0, "record_writes": 0, "credential_store_reads": 0,
          "lock_protocol": "original existing bootstrap.lock EX|NB, read-only fd",
          "all_writer_closure_verified": False,
          "released_request_reexecuted": False, "future_bind_authorized": False,
          "scan_attempts": 0, "source_before": {}, "source_after": {}}
LOCK = None
CODE = 1

def need(ok, rule):
    if not ok:
        raise BootstrapError(rule)

def tick():
    need(time.monotonic() - START < 25, "READONLY_OUTER_DEADLINE")

def meta(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns)]

def pinned_read(path, expected):
    tick()
    parent, name = _open_status_parent(path)
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        try:
            before = os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                 and before.st_nlink == 1 and not before.st_mode & 0o022
                 and before.st_size == expected["bytes"] <= 131072,
                 "READONLY_SOURCE_IDENTITY")
            parts, remaining = [], before.st_size
            while remaining:
                tick()
                part = os.read(fd, min(65536, remaining))
                need(bool(part), "READONLY_SOURCE_SHORT_READ")
                parts.append(part)
                remaining -= len(part)
            value = b"".join(parts)
            need(meta(before) == meta(os.fstat(fd))
                 == meta(os.stat(name, dir_fd=parent, follow_symlinks=False)),
                 "READONLY_SOURCE_CHANGED")
            need(hashlib.sha256(value).hexdigest() == expected["sha256"],
                 "READONLY_SOURCE_HASH")
            return value, {"pin": expected, "metadata": meta(before)}
        finally:
            os.close(fd)
    finally:
        os.close(parent)

try:
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
         and __debug__, "READONLY_ISOLATED")
    resource.setrlimit(resource.RLIMIT_CPU, (22, 24))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    helper_raw = sys.stdin.buffer.read(16385)
    need(len(helper_raw) == 8539
         and hashlib.sha256(helper_raw).hexdigest()
             == "a17965b5c811e082a67b0adfbf0bdc7e3d9c95a9e497cd044e37e7d6441db973",
         "READONLY_FROZEN_STDIN_HELPER")
    RESULT["helper_source"] = {"delivery": "fixed bounded stdin",
                              "bytes": len(helper_raw),
                              "sha256": hashlib.sha256(helper_raw).hexdigest()}
    originals = {}
    for path, expected in PINS.items():
        value, observation = pinned_read(path, expected)
        originals[path] = value
        RESULT["source_before"][path] = observation
    auth_source, manager_source = originals[AUTHORIZE].decode(), originals[MANAGER].decode()
    need("class AuthFailure(Exception):\n    def __init__(self, code: str):\n        self.code = code\n        super().__init__(code)\n" in auth_source
         and "def _open_status_parent(path: str) -> tuple[int, str]:\n    \"\"\"Open a private, owned parent through symlink-free directory descriptors.\"\"\"\n    if not isinstance(path, str) or not path.startswith(\"/\") or len(path) > 4096:\n        raise AuthFailure(\"AUTH_STATUS_PATH_UNSAFE\")\n    parts = path.split(\"/\")[1:]\n    if not parts or any(part in (\"\", \".\", \"..\") for part in parts):\n        raise AuthFailure(\"AUTH_STATUS_PATH_UNSAFE\")\n    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC\n    uid = os.getuid()\n    fd = os.open(\"/\", flags)\n    try:\n        for part in parts[:-1]:\n            child = os.open(part, flags, dir_fd=fd)\n            os.close(fd)\n            fd = child\n            info = os.fstat(fd)\n            if info.st_uid not in (0, uid) or info.st_mode & 0o022:\n                raise AuthFailure(\"AUTH_STATUS_PATH_UNSAFE\")\n        parent = os.fstat(fd)\n        if parent.st_uid != uid or parent.st_mode & 0o022:\n            raise AuthFailure(\"AUTH_STATUS_PATH_UNSAFE\")\n        try:\n            target = os.stat(parts[-1], dir_fd=fd, follow_symlinks=False)\n        except FileNotFoundError:\n            target = None\n        if target and (\n            not stat.S_ISREG(target.st_mode)\n            or target.st_uid != uid\n            or target.st_nlink != 1\n        ):\n            raise AuthFailure(\"AUTH_STATUS_PATH_UNSAFE\")\n        return fd, parts[-1]\n    except BaseException:\n        os.close(fd)\n        raise\n" in auth_source
         and "class BootstrapError(Exception):\n    def __init__(self, code):\n        self.code = code\n" in manager_source
         and "    def path(self, key):\n        if not isinstance(key, str) or not SAFE_KEY.fullmatch(key):\n            raise BootstrapError(\"INVALID_REQUEST_KEY\")\n        return self.provision / (hashlib.sha256(key.encode()).hexdigest() + \".json\")" in manager_source,
         "READONLY_ORIGINAL_DEFINITIONS")
    parent, name = _open_status_parent(str(ROOT / "bootstrap.lock"))
    try:
        LOCK = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
        info = os.fstat(LOCK)
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
             and info.st_nlink == 1 and not info.st_mode & 0o077,
             "READONLY_EXISTING_LOCK_UNSAFE")
        fcntl.flock(LOCK, fcntl.LOCK_EX | fcntl.LOCK_NB)
        need(meta(info) == meta(os.stat(name, dir_fd=parent, follow_symlinks=False)),
             "READONLY_LOCK_CHANGED")
        RESULT["lock_before"] = meta(info)
    finally:
        os.close(parent)
    module = types.ModuleType("frozen_history_scan_readonly")
    module.__file__ = HELPER
    exec(compile(helper_raw, HELPER, "exec"), module.__dict__)
    journal = ReadOnlyPathRules()
    journal.provision = ROOT / "provisioning"
    RESULT["scan_attempts"] = 1
    RESULT["scan"] = module.scan_kernel_unknown_locked(
        journal, KEY, ENDPOINT, open_status_parent=_open_status_parent,
        failure_type=BootstrapError)
    RESULT["scope"] = "current historical key/endpoint only; not future cloud allocation"
    RESULT["key"] = KEY
    RESULT["endpoint"] = ENDPOINT
    for path, expected in PINS.items():
        value, observation = pinned_read(path, expected)
        need(value == originals[path] and observation == RESULT["source_before"][path],
             "READONLY_FINAL_SOURCE_CHANGED")
        RESULT["source_after"][path] = observation
    need(meta(os.fstat(LOCK)) == RESULT["lock_before"]
         == meta(os.stat(ROOT / "bootstrap.lock", follow_symlinks=False)),
         "READONLY_FINAL_LOCK_CHANGED")
    tick()
    CODE = 0
except BaseException as exc:
    RESULT["first_error"] = {"type": type(exc).__name__, "code": getattr(exc, "code", None)}
finally:
    if LOCK is not None:
        try:
            os.close(LOCK)
            RESULT["lock_closed"] = True
        except BaseException as exc:
            RESULT["late_errors"].append({"type": type(exc).__name__})
            CODE = 1
    RESULT["complete"] = CODE == 0 and RESULT["first_error"] is None
    RESULT["elapsed_seconds"] = time.monotonic() - START
    raw = json.dumps(RESULT, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    if len(raw.encode()) > 32768:
        raise BootstrapError("READONLY_OUTPUT_CAP")
    print(raw, flush=True)
raise SystemExit(CODE)
