"""Route one explicit connection-only observation; retain every old route."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import stat
import sys

OLD = ".hepta-colab-releases/fixed-connection-observation-wire-r1/connection_dispatcher.py"
OLD_SHA256 = "b12132742000592ea6c440621db9e98208dcb1dcbdfaff986e727046c9cce407"
OBSERVATION_SHA256 = "47f62b61a4a24664735490ebc5ccacc3ea1d67bf940819cd463f84f58129d3e3"


def source(path, expected):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            if info.st_uid not in (0, os.geteuid()) or info.st_mode & 0o022:
                raise ValueError("SOURCE_PARENT_UNSAFE")
        item = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
        try:
            before = os.fstat(item)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_uid not in (0, os.geteuid()) or before.st_mode & 0o022
                    or not 1 <= before.st_size <= 65536):
                raise ValueError("SOURCE_FILE_UNSAFE")
            raw = b""
            while len(raw) <= 65536:
                chunk = os.read(item, min(65536, 65537 - len(raw)))
                if not chunk:
                    break
                raw += chunk
            identity = lambda value: (value.st_dev, value.st_ino, value.st_size,
                                      value.st_mtime_ns, value.st_ctime_ns)
            if (identity(before) != identity(os.fstat(item))
                    or identity(before) != identity(os.stat(
                        path.name, dir_fd=fd, follow_symlinks=False))
                    or hashlib.sha256(raw).hexdigest() != expected):
                raise ValueError("SOURCE_CHANGED")
            return raw
        finally:
            os.close(item)
    finally:
        os.close(fd)


def load(path, name, expected):
    raw = source(path, expected)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def dispatch_plan(argv):
    original = load(Path(pwd.getpwuid(os.geteuid()).pw_dir) / OLD,
                    "_hepta_prior_connection_dispatcher", OLD_SHA256)
    if not (len(argv) == 9 and tuple(argv[1:3]) == ("manage", "connection-observe")
            and tuple(argv[-2:]) == ("--observation-id", "connection-only-r2")):
        return original.dispatch_plan(argv)
    observer = load(Path(__file__).with_name("connection_observation.py"),
                    "_hepta_explicit_connection_observer", OBSERVATION_SHA256)
    return observer.plan(argv)


def main(argv=None):
    os.umask(0o077)
    try:
        plan = dispatch_plan(sys.argv[1:] if argv is None else argv)
        os.execve(plan.command[0], plan.command, plan.environment())
    except Exception as exc:
        code = getattr(exc, "code", None)
        print(json.dumps({"status": "blocked", "error_class": type(exc).__name__,
                          "error_code": code if isinstance(code, str) and
                          code.startswith("CONNECTION_") else "CONNECTION_ROUTE_UNAVAILABLE"}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

