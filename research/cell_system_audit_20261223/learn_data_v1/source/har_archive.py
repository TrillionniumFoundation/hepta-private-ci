"""Bounded official HAR archive admission; never extracts members to filesystem."""
from pathlib import Path, PurePosixPath
import hashlib
import io
import json
import os
import stat
import zipfile

from har_numeric import require

MAX_ARCHIVE = 80 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
CHANNELS = ("body_acc_x", "body_acc_y", "body_acc_z", "body_gyro_x", "body_gyro_y", "body_gyro_z")
PREFIX = "UCI HAR Dataset/"
ALLOWED = {PREFIX + "README.txt", PREFIX + "activity_labels.txt"}
for _split in ("train", "test"):
    ALLOWED |= {PREFIX + _split + "/subject_" + _split + ".txt",
                PREFIX + _split + "/y_" + _split + ".txt"}
    ALLOWED |= {PREFIX + _split + "/Inertial Signals/" + c + "_" + _split + ".txt"
                for c in CHANNELS}

def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()

def read_pinned(path, expected_sha, maximum):
    path = Path(path)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular unique source")
        require(0 < before.st_size <= maximum, "bounded source extent")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        after = os.fstat(descriptor)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                "source changed during read")
        require(len(raw) == before.st_size and sha_bytes(raw) == expected_sha, "source identity")
        return raw
    finally:
        os.close(descriptor)

def inventory(archive):
    members = archive.infolist()
    require(0 < len(members) <= 256, "bounded ZIP inventory")
    names = [x.filename for x in members]
    require(len(names) == len(set(names)), "duplicate ZIP member")
    require(sum(x.file_size for x in members) <= MAX_EXPANDED, "bounded ZIP expansion")
    result = []
    for member in members:
        name = member.filename
        path = PurePosixPath(name)
        require(len(name) <= 256 and "\x00" not in name and "\\" not in name
                and not path.is_absolute() and ".." not in path.parts,
                "relative normalized ZIP member")
        require(name.rstrip("/") == path.as_posix() and name.rstrip("/") not in ("", "."),
                "canonical ZIP path")
        kind = stat.S_IFMT(member.external_attr >> 16)
        require(kind in (0, stat.S_IFREG, stat.S_IFDIR), "regular ZIP member or directory")
        require(kind == 0 or (kind == stat.S_IFDIR) == member.is_dir(), "ZIP type consistency")
        require(member.flag_bits & 1 == 0, "unencrypted official data ZIP")
        require(member.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                "supported official ZIP compression")
        require(0 <= member.file_size <= 128 * 1024 * 1024, "bounded member extent")
        result.append({"name": name, "bytes": member.file_size,
                       "compressed_bytes": member.compress_size, "crc32": member.CRC,
                       "directory": member.is_dir()})
    return result

class SourceArchive:
    def __init__(self, path, expected_sha, container):
        require(container in ("direct", "nested"), "explicit container mode")
        raw = read_pinned(path, expected_sha, MAX_ARCHIVE)
        outer = zipfile.ZipFile(io.BytesIO(raw), "r")
        self.outer_inventory = inventory(outer)
        self.archive_sha256 = expected_sha
        self.archive_bytes = len(raw)
        self.container = container
        self.outer = outer
        self.inner_identity = None
        if container == "nested":
            member = outer.getinfo("UCI HAR Dataset.zip")
            require(not member.is_dir() and 0 < member.file_size <= MAX_ARCHIVE, "bounded inner archive")
            body = outer.read(member)
            require(len(body) == member.file_size, "complete inner archive")
            self.inner_identity = {"name": member.filename, "bytes": len(body), "sha256": sha_bytes(body)}
            self.selected = zipfile.ZipFile(io.BytesIO(body), "r")
            self.inner_inventory = inventory(self.selected)
        else:
            self.selected = outer
            self.inner_inventory = self.outer_inventory
        require(ALLOWED <= set(self.selected.namelist()), "complete declared raw-channel/metadata inventory")
        self.reads = {}

    def read(self, name):
        require(name in ALLOWED, "unlisted member access; 561-feature table is excluded")
        info = self.selected.getinfo(name)
        raw = self.selected.read(info)
        require(len(raw) == info.file_size, "complete CRC-checked selected member")
        old = self.reads.get(name)
        identity = {"bytes": len(raw), "sha256": sha_bytes(raw)}
        if old is not None:
            require(old["bytes"] == identity["bytes"] and old["sha256"] == identity["sha256"],
                    "repeated member identity")
            identity["reads"] = old["reads"] + 1
        else:
            identity["reads"] = 1
        self.reads[name] = identity
        return raw

    def close(self):
        if self.selected is not self.outer:
            self.selected.close()
        self.outer.close()

def put(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha_bytes(raw)}

def put_json(path, value):
    return put(path, (json.dumps(value, ensure_ascii=False, indent=2,
                                sort_keys=True, allow_nan=False) + "\n").encode())

def put_jsonl(path, rows):
    raw = b"".join((json.dumps(row, ensure_ascii=False, separators=(",", ":"),
                              sort_keys=True, allow_nan=False) + "\n").encode()
                   for row in rows)
    return put(path, raw)
