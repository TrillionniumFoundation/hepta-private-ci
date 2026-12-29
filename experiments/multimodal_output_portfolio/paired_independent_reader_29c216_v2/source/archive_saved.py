"""Stream saved ZIP originals. No extraction or execution of their members."""
from pathlib import Path, PurePosixPath
import hashlib
import stat
import struct
import zipfile
from reader_io import require, pin, stat_identity

CHUNK = 1 << 20

def sha_stream(stream, limit, deadline_check):
    digest = hashlib.sha256(); count = 0
    while True:
        deadline_check()
        block = stream.read(min(CHUNK, limit + 1 - count))
        if not block: break
        count += len(block)
        require(count <= limit, "stream byte bound exceeded")
        digest.update(block)
    return {"bytes": count, "sha256": digest.hexdigest()}

def checked_name(name):
    require(type(name) is str and bool(name) and "\\" not in name and "\x00" not in name,
            "ZIP member name type")
    clean = name[:-1] if name.endswith("/") else name
    parts = clean.split("/")
    require(all(x not in ("", ".", "..") for x in parts), "safe ZIP member components")
    parsed = PurePosixPath(clean)
    require(not parsed.is_absolute() and parsed.as_posix() == clean, "canonical ZIP member path")
    return name

def check_eof(path):
    size = path.stat().st_size
    require(size >= 22, "complete ZIP end record")
    with path.open("rb") as stream:
        stream.seek(max(0, size - 65557)); tail = stream.read()
    signature = b"PK\x05\x06"; at = tail.rfind(signature); valid = False
    while at >= 0:
        if at + 22 <= len(tail):
            disk, central_disk, entries_disk, entries_total, central_size, central_at, comment_size = (
                struct.unpack_from("<4H2LH", tail, at + 4))
            if at + 22 + comment_size == len(tail):
                require(disk == 0 and central_disk == 0 and entries_disk == entries_total,
                        "single-disk ZIP")
                valid = True; break
        at = tail.rfind(signature, 0, at)
    require(valid, "ZIP EOF and complete comment; no trailing bytes")

class SavedZip:
    """Finite original archive with an independent full-member inventory."""
    def __init__(self, binding, *, max_archive_bytes, max_members, max_raw_bytes,
                 max_member_bytes, deadline_check):
        require(type(binding) is dict and {"path", "bytes", "sha256"} <= set(binding),
                "complete original ZIP binding")
        path = Path(binding["path"])
        require(path.is_absolute() and path.is_file() and not path.is_symlink(), "absolute regular ZIP")
        for limit in (max_archive_bytes, max_members, max_raw_bytes, max_member_bytes):
            require(type(limit) is int and limit > 0, "explicit finite archive bound")
        require(type(binding["bytes"]) is int and 0 < binding["bytes"] <= max_archive_bytes,
                "original archive size bound")
        self.path = path; self.binding = {k: binding[k] for k in ("bytes", "sha256")}
        self.before = stat_identity(path); self.deadline_check = deadline_check
        require(self.before[2] == binding["bytes"], "archive exact file size")
        with path.open("rb") as stream:
            require(sha_stream(stream, max_archive_bytes, deadline_check) == self.binding,
                    "archive whole SHA")
        check_eof(path)
        self.archive = zipfile.ZipFile(path, "r"); self.inventory = {}
        try:
            infos = self.archive.infolist()
            require(len(infos) <= max_members, "archive member count bound")
            total = 0
            for info in infos:
                deadline_check(); name = checked_name(info.filename)
                require(name not in self.inventory, "duplicate archive member")
                require(not bool(info.flag_bits & 1), "encrypted member rejected")
                mode = (info.external_attr >> 16) & 0xffff
                require(not stat.S_ISLNK(mode), "ZIP symlink rejected")
                require(not mode or stat.S_IFMT(mode) in (0, stat.S_IFREG, stat.S_IFDIR),
                        "ZIP special file rejected")
                require(0 <= info.file_size <= max_member_bytes, "member raw size bound")
                total += info.file_size
                require(total <= max_raw_bytes, "archive expanded byte bound")
                with self.archive.open(info, "r") as stream:
                    item = sha_stream(stream, max_member_bytes, deadline_check)
                require(item["bytes"] == info.file_size, "member complete EOF")
                if info.is_dir(): require(item["bytes"] == 0, "empty directory entry")
                self.inventory[name] = {**item, "crc32": "%08x" % info.CRC,
                    "compressed_bytes": info.compress_size, "is_directory": info.is_dir()}
            self.expanded_bytes = total
            require(stat_identity(path) == self.before, "archive unchanged during inventory")
        except BaseException:
            self.archive.close(); raise

    def member(self, name, cap):
        self.deadline_check(); checked_name(name)
        require(name in self.inventory and not self.inventory[name]["is_directory"], "saved member exists")
        expected = self.inventory[name]
        require(type(cap) is int and 0 <= expected["bytes"] <= cap, "selected member cap")
        with self.archive.open(name, "r") as stream:
            raw = stream.read(cap + 1)
            require(len(raw) <= cap and stream.read(1) == b"", "selected member complete EOF")
        require(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "selected original identity")
        return raw

    def verify_unchanged(self):
        self.deadline_check()
        require(stat_identity(self.path) == self.before, "original ZIP unchanged after audit")
        with self.path.open("rb") as stream:
            require(sha_stream(stream, self.binding["bytes"], self.deadline_check) == self.binding,
                    "original ZIP final whole SHA")

    def close(self):
        self.archive.close()
