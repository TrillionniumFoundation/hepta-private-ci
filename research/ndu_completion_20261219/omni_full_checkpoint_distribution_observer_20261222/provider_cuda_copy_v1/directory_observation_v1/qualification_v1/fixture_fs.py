"""Synthetic OS/fd model only; never opens a provider path or loads an ELF."""
import contextlib
import hashlib
import os as real_os
from pathlib import PurePosixPath
import stat
from types import SimpleNamespace


class Clock:
    def __init__(self):
        self.now, self.calls = 0.0, 0

    def monotonic(self):
        self.calls += 1
        return self.now


class FakePath:
    def __init__(self, fs, value):
        self.fs, self.value = fs, str(PurePosixPath(str(value)))

    @property
    def parts(self):
        return PurePosixPath(self.value).parts

    def __str__(self):
        return self.value

    def __eq__(self, other):
        return isinstance(other, FakePath) and self.value == other.value

    def __truediv__(self, value):
        return FakePath(self.fs, PurePosixPath(self.value) / value)

    def resolve(self, strict=False):
        if strict and self.value not in self.fs.nodes:
            raise FileNotFoundError(self.value)
        if self.fs.fault == "canonical_changed" and self.value == self.fs.provider:
            return FakePath(self.fs, "/wrong/canonical")
        return self

    def is_relative_to(self, other):
        return PurePosixPath(self.value).is_relative_to(str(other))

    def stat(self):
        return self.fs.lstat(self.value)


class FakeOS:
    O_RDONLY, O_DIRECTORY = real_os.O_RDONLY, real_os.O_DIRECTORY
    O_NOFOLLOW, O_CLOEXEC, O_NONBLOCK = real_os.O_NOFOLLOW, real_os.O_CLOEXEC, real_os.O_NONBLOCK

    def __init__(self, helper, body, fault=""):
        self.provider, self.reference = helper.PROVIDER, helper.REFERENCE
        self.body, self.fault, self.clock = body, fault, Clock()
        self.nodes, self.contents, self.fds = {}, {}, {}
        self.opened, self.close_attempts, self.flags = [], [], []
        self.reads, self.nextfd, self.last_file = 0, 100, None
        for path in (self.reference, self.provider):
            p = PurePosixPath(path)
            for parent in reversed(p.parents):
                self.nodes.setdefault(str(parent), self._stat(stat.S_IFDIR | 0o755, len(self.nodes) + 1000, 0))
        for path, inode in ((self.reference, 10), (self.provider, 20)):
            self.nodes[path] = self._stat(stat.S_IFREG | 0o644, inode, len(body))
            self.contents[path] = body
        parent = str(PurePosixPath(self.provider).parent)
        changes = {"file_symlink": (self.provider, "st_mode", stat.S_IFLNK | 0o777),
            "parent_symlink": (parent, "st_mode", stat.S_IFLNK | 0o777),
            "parent_uid": (parent, "st_uid", 1000), "parent_write": (parent, "st_mode", stat.S_IFDIR | 0o775),
            "file_uid": (self.provider, "st_uid", 1000), "file_write": (self.provider, "st_mode", stat.S_IFREG | 0o664),
            "file_hardlink": (self.provider, "st_nlink", 2), "file_special": (self.provider, "st_mode", stat.S_IFIFO | 0o600),
            "file_extent": (self.provider, "st_size", len(body) - 1)}
        if fault in changes:
            path, key, value = changes[fault]
            setattr(self.nodes[path], key, value)
        if fault in {"reference_parent_uid", "reference_parent_close_error"}:
            self.nodes["/usr/local/lib"].st_uid = 1000
        if fault == "reference_parent_write":
            self.nodes["/usr/local/lib"].st_mode = stat.S_IFDIR | 0o775
        if fault == "body_hash":
            self.contents[self.provider] = bytes([body[0] ^ 1]) + body[1:]
        if fault == "extra_byte":
            self.contents[self.provider] = body + b"x"
        if fault == "deadline_before":
            self.clock.now = 2.0

    @staticmethod
    def _stat(mode, inode, size):
        return SimpleNamespace(st_dev=real_os.makedev(8, 0), st_ino=inode, st_mode=mode,
            st_uid=0, st_gid=0, st_nlink=1, st_size=size, st_mtime_ns=1, st_ctime_ns=1)

    def path(self, value):
        return FakePath(self, value)

    def absolute(self, path, dir_fd=None):
        return str(PurePosixPath(self.fds[dir_fd]["path"]) / str(path)) if dir_fd is not None else str(path)

    def open(self, path, flags, dir_fd=None):
        path = self.absolute(path, dir_fd)
        node = self.nodes[path]
        if stat.S_ISLNK(node.st_mode) and flags & self.O_NOFOLLOW:
            raise OSError("fixture_symlink_no_follow")
        if self.fault == "open_error" and path == self.provider:
            raise OSError("fixture_open_error")
        if self.fault == "changed_before_open" and path == self.provider:
            node.st_ino += 1
        self.nextfd += 1
        fd = self.nextfd
        self.fds[fd] = {"path": path, "pos": 0}
        self.opened.append(fd)
        self.flags.append(flags)
        if not stat.S_ISDIR(node.st_mode):
            self.last_file = path
        return fd

    def stat(self, path, dir_fd=None, follow_symlinks=True):
        return SimpleNamespace(**vars(self.nodes[self.absolute(path, dir_fd)]))

    def fstat(self, fd):
        item = self.fds[fd]
        if self.fault == "changed_during_read" and item["path"] == self.provider and item["pos"]:
            self.nodes[self.provider].st_mtime_ns = 2
        return self.stat(item["path"])

    def lstat(self, path):
        path = str(path)
        result = self.stat(path)
        if self.last_file == self.reference and path == "/usr/local/lib":
            if self.fault == "reference_recheck_uid":
                result.st_uid = 1000
            elif self.fault == "reference_recheck_write":
                result.st_mode = stat.S_IFDIR | 0o775
            elif self.fault == "reference_recheck_inode":
                result.st_ino += 1
        if self.last_file == self.provider:
            if self.fault == "changed_path_after_read" and path == self.provider:
                result.st_ino += 1
            if self.fault == "changed_parent_after_read" and path == str(PurePosixPath(self.provider).parent):
                result.st_ino += 1
        return result

    def read(self, fd, size):
        self.reads += 1
        item = self.fds[fd]
        target = item["path"] == self.provider
        if target and self.fault in {"read_error", "read_and_close_error"}:
            raise OSError("fixture_read_error")
        if self.fault == "read_limit":
            size = min(size, 1)
        elif self.fault == "short_reads":
            size = min(size, 1000)
        if target and self.fault == "early_eof" and item["pos"]:
            return b""
        body = self.contents[item["path"]]
        result = body[item["pos"]:item["pos"] + size]
        item["pos"] += len(result)
        if target and self.fault == "deadline_after_read":
            self.clock.now = 2.0
        return result

    def close(self, fd):
        self.close_attempts.append(fd)
        path = self.fds[fd]["path"]
        if ((path == self.provider and self.fault in {"close_error", "read_and_close_error"}) or
                (path == "/usr/local/lib" and self.fault == "reference_parent_close_error")):
            raise OSError("fixture_close_error")
        del self.fds[fd]

    def major(self, value):
        return real_os.major(value)

    def minor(self, value):
        if self.fault == "deadline_final":
            self.clock.now = 2.0
        return real_os.minor(value)

    def legacy_identity(self, path, deadline):
        path = str(path)
        body, st = self.contents[path], self.nodes[path]
        return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}, [
            st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

    def lifecycle(self):
        return (sorted(self.opened) == sorted(self.close_attempts) and
                len(self.close_attempts) == len(set(self.close_attempts)) and
                all(flags & self.O_NOFOLLOW and flags & self.O_CLOEXEC for flags in self.flags) and
                self.reads <= 4096)


@contextlib.contextmanager
def patched(helper, fs):
    original = helper.os, helper.Path, helper.time
    helper.os, helper.Path, helper.time = fs, fs.path, fs.clock
    try:
        yield
    finally:
        helper.os, helper.Path, helper.time = original
