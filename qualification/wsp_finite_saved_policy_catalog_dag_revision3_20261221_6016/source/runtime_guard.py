"""Python audit and fixed process-profile guards for this stdlib-only child.

This is not an OS syscall sandbox. The fixed source uses no untrusted plugins,
SDK, network, subprocess, model, native target or dynamic-library interface.
The parent separately imposes CPU, wall, address-space and output limits.
"""
import hashlib
import os
from pathlib import Path
import resource
import stat
import sys


def need(condition, message):
    if not condition:
        raise ValueError(message)


def read_pin(pin):
    path = Path(pin["path"])
    need(path.is_absolute() and not path.is_symlink(), "fixed regular absolute input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == pin["bytes"], "single-link fixed-size input")
        data = stream.read(pin["bytes"] + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, field) == getattr(after, field) for field in fields),
         "unchanged pinned read")
    need(len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"],
         "whole input SHA256")
    return data


def profile(expected):
    actual = {
        "python_version": sys.version,
        "implementation": sys.implementation.name,
        "executable": str(Path(sys.executable).resolve()),
        "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "as": list(resource.getrlimit(resource.RLIMIT_AS)),
        "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
        "nproc": list(resource.getrlimit(resource.RLIMIT_NPROC)),
        "float_layout": {"radix": sys.float_info.radix, "mant_dig": sys.float_info.mant_dig,
                         "max_exp": sys.float_info.max_exp, "min_exp": sys.float_info.min_exp},
        "uname": list(os.uname()),
        "pid": os.getpid(), "uid": os.getuid(),
    }
    for key in ("python_version", "implementation", "executable", "affinity", "nice",
                "cpu", "as", "fsize", "nofile", "nproc", "float_layout"):
        need(actual[key] == expected[key], "frozen child profile: " + key)
    return actual


class Audit:
    def __init__(self, read_files, output_root, entry_record):
        self.read_files = frozenset(str(Path(p)) for p in read_files)
        self.output_root = str(Path(output_root))
        self.entry_record = str(Path(entry_record))
        self.denials = []
        self.fixed_origin_read_events = []
        self.read_open_events = 0
        self.write_open_events = 0

    def output(self, path):
        return path == self.output_root or path.startswith(self.output_root + os.sep)

    def deny(self, event, detail):
        item = {"event": event, "detail": str(detail)[:2048]}
        if len(self.denials) < 64:
            self.denials.append(item)
        raise PermissionError("frozen child audit refused: " + event + " " + str(detail)[:256])

    def hook(self, event, args):
        if event == "open":
            target, mode, flags = args
            # Only descriptors opened through the same audit after installation
            # or inherited stdin/stdout/stderr are present in this fixed source.
            if type(target) is int:
                return
            if not isinstance(target, (str, bytes, os.PathLike)):
                self.deny(event, "non-path open")
            path = os.path.abspath(os.fsdecode(target))
            writing = bool((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT |
                                            os.O_TRUNC | os.O_APPEND))
            if isinstance(mode, str) and any(c in mode for c in "wax+"):
                writing = True
            if writing:
                if not (self.output(path) or path == self.entry_record):
                    self.deny(event, path)
                self.write_open_events += 1
            else:
                if path not in self.read_files and not self.output(path) and path != self.entry_record:
                    self.deny(event, path)
                self.read_open_events += 1
                if path in self.read_files and path.endswith(".py"):
                    self.fixed_origin_read_events.append({"path": path, "mode": mode, "flags": flags})
        elif event == "os.mkdir":
            path = os.path.abspath(os.fsdecode(args[0]))
            if not self.output(path):
                self.deny(event, path)
        elif event.startswith("socket.") or event.startswith("ctypes.") or event in {
            "subprocess.Popen", "os.system", "os.fork", "os.forkpty", "os.posix_spawn",
            "os.exec", "os.spawn", "os.symlink", "os.link", "os.rename", "os.remove",
            "os.rmdir", "shutil.rmtree", "os.truncate"}:
            self.deny(event, args)

    def install(self):
        sys.addaudithook(self.hook)

    def snapshot(self):
        return {"denials": list(self.denials), "denial_count": len(self.denials),
                "read_open_events": self.read_open_events,
                "write_open_events": self.write_open_events,
                "bound_source_origin_reads": list(self.fixed_origin_read_events),
                "unbound_cache_reads_allowed": False,
                "os_syscall_sandbox_claimed": False}
