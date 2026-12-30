"""Bounded, private, exclusive-file output; partial writes remain attributable."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from b07_contract import LIMITS, OUTPUT, check

def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")

def error_record(error):
    return {"type": type(error).__name__, "message": str(error)[:512]}

class PrivateStore:
    def __init__(self, root):
        self.root = Path(root)
        check(self.root == OUTPUT, "the fixed fresh private output directory")
        for path in [self.root.parent] + list(self.root.parent.parents):
            check(path.is_dir() and not path.is_symlink(), "non-symlink output ancestor")
        os.umask(0o077)
        os.mkdir(self.root, 0o700)
        self.bytes = 0
        self.files = 0
        self.directories = 1
        self.records = []
        self.retention_errors = []
        self._sync_dir(self.root.parent)

    def _sync_dir(self, path):
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def path(self, relative):
        parts = relative.split("/")
        check(parts and all(re.fullmatch(r"[A-Za-z0-9_.-]+", p)
                            and p not in (".", "..") for p in parts), "private relative path")
        return self.root.joinpath(*parts)

    def _parents(self, path):
        missing = []
        current = path.parent
        while current != self.root:
            check(self.root in current.parents, "output descendant")
            if current.exists():
                check(current.is_dir() and not current.is_symlink(), "private parent kind")
                break
            missing.append(current)
            current = current.parent
        check(self.directories + len(missing) <= LIMITS["retained_directories"], "directory cap")
        for directory in reversed(missing):
            os.mkdir(directory, 0o700)
            self.directories += 1
            self._sync_dir(directory.parent)

    def open(self, relative, maximum):
        check(type(maximum) is int and 0 <= maximum <= LIMITS["response_body_and_header_bytes"],
              "output file bound")
        path = self.path(relative)
        self._parents(path)
        check(self.files < LIMITS["retained_files"], "retained file count")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.files += 1
        row = {"relative_path": relative, "bytes": 0, "sha256": None,
               "complete_write": False, "fsync_succeeded": False}
        self.records.append(row)
        return PrivateFile(self, path, fd, maximum, row)

    def write(self, relative, value, maximum):
        check(type(value) is bytes and len(value) <= maximum, "bounded byte artifact")
        with self.open(relative, maximum) as output:
            output.write(value)
        return dict(output.record)

    def json(self, relative, value):
        return self.write(relative, canonical(value), LIMITS["metadata_file_bytes"])

    def totals(self):
        return {"file_bytes": self.bytes, "regular_files": self.files,
                "directories_including_root": self.directories,
                "meaning": "written file lengths, not allocated filesystem blocks"}

class PrivateFile:
    def __init__(self, store, path, fd, maximum, record):
        self.store, self.path, self.fd = store, path, fd
        self.maximum, self.record = maximum, record
        self.digest = hashlib.sha256()
        self.closed = False

    def write(self, data):
        check(type(data) is bytes, "bytes-only private writer")
        check(self.record["bytes"] + len(data) <= self.maximum, "single-file write cap")
        check(self.store.bytes + len(data) <= LIMITS["retained_bytes"], "retained byte cap")
        cursor = 0
        while cursor < len(data):
            amount = os.write(self.fd, data[cursor:])
            check(amount > 0, "zero-byte write")
            actual = data[cursor:cursor+amount]
            self.digest.update(actual)
            self.record["bytes"] += amount
            self.store.bytes += amount
            cursor += amount

    def __enter__(self):
        return self

    def __exit__(self, kind, primary, traceback):
        secondary = []
        try:
            os.fsync(self.fd)
            self.record["fsync_succeeded"] = True
        except BaseException as error:
            secondary.append(error)
        try:
            os.close(self.fd)
        except BaseException as error:
            secondary.append(error)
        self.closed = True
        self.record["sha256"] = self.digest.hexdigest()
        self.record["complete_write"] = primary is None and not secondary
        try:
            self.store._sync_dir(self.path.parent)
        except BaseException as error:
            secondary.append(error)
            self.record["complete_write"] = False
        for error in secondary:
            self.store.retention_errors.append(dict(error_record(error),
                                                   path=self.record["relative_path"]))
        if primary is None and secondary:
            raise secondary[0]
        return False

def regular_file_identity(path, maximum):
    path = Path(path)
    before = path.lstat()
    check(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
          and before.st_size <= maximum, "bounded private regular file")
    digest, amount = hashlib.sha256(), 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb", buffering=0) as source:
        opened = os.fstat(source.fileno())
        check((before.st_dev, before.st_ino) == (opened.st_dev, opened.st_ino), "file identity changed")
        while True:
            chunk = source.read(65536)
            if not chunk:
                break
            amount += len(chunk)
            check(amount <= maximum, "private read cap")
            digest.update(chunk)
        after = os.fstat(source.fileno())
    check((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns)
          and amount == before.st_size, "private file changed while hashing")
    return {"bytes": amount, "sha256": digest.hexdigest()}
