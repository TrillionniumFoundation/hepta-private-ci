"""Finite synthetic reference/create filesystem; no actual provider or directory admission."""
import os as real_os
from pathlib import PurePosixPath
import stat
from fixture_fs import FakeOS, FakePath

OUTPUT = "/owned/qualification/official_wheels"


class ReferencePath(FakePath):
    @property
    def parent(self):
        return ReferencePath(self.fs, PurePosixPath(self.value).parent)

    def __truediv__(self, value):
        return ReferencePath(self.fs, PurePosixPath(self.value) / value)

    def is_absolute(self):
        return PurePosixPath(self.value).is_absolute()

    def open(self, mode):
        return MemoryFile(self.fs, self.value, mode)


class ReferenceFS(FakeOS):
    def __init__(self, helper, body, fault=""):
        super().__init__(helper, body, "" if fault.startswith("reference_") else fault)
        self.fault, self.legacy_calls = fault, 0
        self.protected = OUTPUT + "/" + helper.REFERENCE_DIRECTORY + "/" + helper.REFERENCE_LEAF
        self.reference_parent = str(PurePosixPath(self.protected).parent)
        for p in reversed(PurePosixPath(self.protected).parents):
            self.nodes.setdefault(str(p), self._stat(stat.S_IFDIR | 0o755, len(self.nodes) + 2000, 0))
        self.nodes[self.protected] = self._stat(stat.S_IFREG | 0o444, 30, len(body))
        self.contents[self.protected] = body
        parents = [{"path": str(p), "stat": helper.directory(self.nodes[str(p)])}
                   for p in reversed(PurePosixPath(self.protected).parents)]
        self.proof = {"schema": "hepta.cuda.protected-reference.v1", "output_root": OUTPUT,
            "reference": {"path": self.protected, "identity": dict(helper.IDENTITY),
                          "stat": helper.node(self.nodes[self.protected]), "parents": parents},
            "wheel": dict(helper.WHEEL), "member": helper.MEMBER,
            "origin": "same_full_sha_verified_official_wheel_tail", "installed": False}
        if fault in {"reference_parent_uid", "reference_parent_close_error"}:
            self.nodes[self.reference_parent].st_uid = 1000
        if fault == "reference_parent_write":
            self.nodes[self.reference_parent].st_mode = stat.S_IFDIR | 0o775

    def path(self, value):
        return ReferencePath(self, value)

    def lstat(self, path):
        path = str(path)
        result = super().lstat(path)
        if self.last_file == self.protected and path == self.reference_parent:
            if self.fault == "reference_recheck_uid":
                result.st_uid = 1000
            elif self.fault == "reference_recheck_write":
                result.st_mode = stat.S_IFDIR | 0o775
            elif self.fault == "reference_recheck_inode":
                result.st_ino += 1
        return result

    def close(self, fd):
        if self.fault == "reference_parent_close_error" and self.fds[fd]["path"] == self.reference_parent:
            self.close_attempts.append(fd)
            raise OSError("fixture_close_error")
        super().close(fd)

    def legacy_identity(self, path, deadline):
        self.legacy_calls += 1
        if self.fault == "close_installed_late" and self.legacy_calls == 3:
            self.contents[self.reference] = bytes([self.body[0] ^ 1]) + self.body[1:]
        return super().legacy_identity(path, deadline)

    def registered(self):
        identity, saved = self.legacy_identity(self.reference, 1.0)
        return {"path": self.reference, "complete": True, "identity": identity, "stat": saved,
                "partial_read_bytes_on_failure": None, "reader": "synthetic_original_identity_contract",
                "reference_output_root": OUTPUT}


class MemoryFile:
    def __init__(self, fs, path, mode):
        if mode not in ("x", "xb"):
            raise ValueError("fixture_only_exclusive_write")
        self.fs, self.binary = fs, mode == "xb"
        self.fd = fs.open(path, fs.O_WRONLY | fs.O_CREAT | fs.O_EXCL | fs.O_NOFOLLOW | fs.O_CLOEXEC,
                          mode=0o600)

    def write(self, data):
        raw = data if self.binary else data.encode("utf-8")
        done = self.fs.write(self.fd, raw)
        if done != len(raw):
            raise OSError("fixture_metadata_short_write")
        return len(data)

    def __enter__(self):
        return self

    def __exit__(self, kind, error, tb):
        self.fs.close(self.fd)


class CreateFS(ReferenceFS):
    O_WRONLY, O_CREAT, O_EXCL = real_os.O_WRONLY, real_os.O_CREAT, real_os.O_EXCL

    def __init__(self, helper, body, fault=""):
        super().__init__(helper, body)
        self.fault = fault
        del self.nodes[self.protected]
        del self.contents[self.protected]
        del self.nodes[self.reference_parent]
        self.write_calls, self.write_bytes, self.fsync_calls, self.mkdirs = [], 0, [], []
        self.protected_write_calls = 0
        if fault == "output_missing":
            del self.nodes[OUTPUT]
        elif fault == "output_symlink":
            self.nodes[OUTPUT].st_mode = stat.S_IFLNK | 0o777
        elif fault == "output_uid":
            self.nodes[OUTPUT].st_uid = 1000
        elif fault == "output_write":
            self.nodes[OUTPUT].st_mode = stat.S_IFDIR | 0o775
        elif fault == "reference_exists":
            self.nodes[self.reference_parent] = self._stat(stat.S_IFDIR | 0o700, 333, 0)

    def open(self, path, flags, mode=0o777, dir_fd=None):
        absolute = self.absolute(path, dir_fd)
        if flags & self.O_CREAT:
            if absolute in self.nodes and flags & self.O_EXCL:
                raise FileExistsError("fixture_existing_file")
            self.nodes[absolute] = self._stat(stat.S_IFREG | mode, 3000 + len(self.nodes), 0)
            self.contents[absolute] = b""
        if absolute not in self.nodes:
            raise FileNotFoundError("fixture_missing_path")
        return super().open(path, flags, dir_fd=dir_fd)

    def mkdir(self, path, mode, dir_fd):
        absolute = self.absolute(path, dir_fd)
        if absolute in self.nodes:
            raise FileExistsError("fixture_existing_directory")
        self.nodes[absolute] = self._stat(stat.S_IFDIR | mode, 3000 + len(self.nodes), 0)
        self.mkdirs.append(absolute)
        if self.fault == "file_race":
            self.nodes[self.protected] = self._stat(stat.S_IFREG | 0o444, 999, 0)
            self.contents[self.protected] = b""

    def write(self, fd, data):
        path = self.fds[fd]["path"]
        is_ref = path == self.protected
        if is_ref:
            self.protected_write_calls += 1
        self.write_calls.append({"path": path, "requested": len(data), "returned": None})
        row = self.write_calls[-1]
        if is_ref and self.fault == "write_and_close" and self.protected_write_calls == 2:
            raise OSError("fixture_write_error")
        size = min(len(data), 1000) if is_ref and self.fault in {"short_write", "write_and_close"} else len(data)
        if is_ref and self.fault == "zero_write":
            size = 0
        old, offset = self.contents[path], self.fds[fd]["pos"]
        self.contents[path] = old[:offset] + bytes(data[:size]) + old[offset + size:]
        self.fds[fd]["pos"] += size
        self.nodes[path].st_size = len(self.contents[path])
        self.nodes[path].st_mtime_ns += int(size > 0)
        self.nodes[path].st_ctime_ns += int(size > 0)
        row["returned"] = size
        self.write_bytes += size
        return size

    def fsync(self, fd):
        self.fsync_calls.append(self.fds[fd]["path"])
        if self.fault == "fsync_error":
            raise OSError("fixture_fsync_error")

    def lstat(self, path):
        result = super().lstat(path)
        if self.fault == "creation_parent_changed" and self.fsync_calls and str(path) == OUTPUT:
            result.st_ino += 1
        return result

    def read(self, fd, size):
        path = self.fds[fd]["path"]
        if path == self.protected and self.fault == "protected_extra" and not self.fds[fd]["pos"]:
            self.contents[path] += b"x"
        return super().read(fd, size)

    def close(self, fd):
        path = self.fds[fd]["path"]
        if path == self.protected and self.fault in {"write_and_close", "close_only"}:
            self.close_attempts.append(fd)
            raise OSError("fixture_close_error")
        super().close(fd)
