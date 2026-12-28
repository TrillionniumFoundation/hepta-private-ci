"""Bound the immutable first-run archive without widening control-file limits."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import stat
import zipfile

from ..io_bound import MAX_CONTROL, stamp
from ..records import decoded, digest, require

ARCHIVE_SHA = "7996928e6102f850fad2bdba5157f6912e924b4cfd664ae0126460b5969723da"
ARCHIVE_BYTES = 26515820
MANIFEST_SHA = "341e7ba4e52c9b9c81c11cfedb02721eda87ba80dbe62cf10552bef984eb9e00"
SHARDS = (
    ("ARCHIVE_MEMBERS_000.json", 421165, "8c8cd8b563101da6e3b5cc99a7dd1f9632e3850586e1ead53b74ebaa8763b782"),
    ("ARCHIVE_MEMBERS_001.json", 428684, "b92cdfb922335886871ae64359bb57435961021753a0c244d9f544eb758f4800"),
    ("ARCHIVE_MEMBERS_002.json", 327356, "cc38c354e0e4489efe6605b70612ee6a339b59a98137adf4b9cbeb79ea90bcca"),
)
MAX_ARCHIVE_MEMBER = 32*1048576
MAX_ARCHIVE_INFLATED = 256*1048576


def member_bytes(archive, name, limit=MAX_CONTROL):
    info = archive.getinfo(name)
    require(not info.is_dir() and not info.flag_bits & 1 and info.file_size <= limit,
            "continuation_bounded_archive_member")
    with archive.open(info) as source:
        raw = source.read(info.file_size+1)
    require(len(raw) == info.file_size, "continuation_archive_member_length")
    return raw


def inventory(archive):
    names = archive.namelist()
    require(len(names) == len(set(names)) == 2953, "continuation_original_archive_inventory")
    raw = member_bytes(archive, "ARCHIVE_MANIFEST.json")
    require(digest(raw) == MANIFEST_SHA, "continuation_original_archive_manifest")
    declared = decoded(raw)
    require(declared["schema"] == "hepta.memory-feedback.live-first-archive.v1"
            and declared["payload_files"] == 2949 and len(declared["shards"]) == 3
            and declared["original_status"] == "failed", "continuation_original_archive_schema")
    rows = {}
    for bound, (name, size, expected) in zip(declared["shards"], SHARDS, strict=True):
        require(Path(bound["path"]).name == name and bound["bytes"] == size
                and bound["sha256"] == expected, "continuation_manifest_shard_binding")
        raw = member_bytes(archive, name)
        require(len(raw) == size and digest(raw) == expected, "continuation_original_shard")
        value = decoded(raw)
        require(value["schema"] == "hepta.feedback-live.archive-members.v1"
                and len(value["members"]) <= 1000, "continuation_shard_schema")
        for item in value["members"]:
            name = item["path"]
            require(type(name) is str and not Path(name).is_absolute()
                    and ".." not in Path(name).parts and name not in rows
                    and type(item["bytes"]) is int and 0 <= item["bytes"] <= MAX_ARCHIVE_MEMBER,
                    "continuation_unique_bounded_payload")
            rows[name] = item
    require(len(rows) == 2949
            and set(names) == set(rows) | {name for name, _, _ in SHARDS} | {"ARCHIVE_MANIFEST.json"}
            and sum(item["bytes"] for item in rows.values()) <= MAX_ARCHIVE_INFLATED,
            "continuation_full_original_member_set")
    for name, row in rows.items():
        info = archive.getinfo(name)
        require(not info.is_dir() and not info.flag_bits & 1 and info.file_size == row["bytes"],
                "continuation_payload_metadata")
        count, hasher = 0, hashlib.sha256()
        with archive.open(info) as source:
            while count <= row["bytes"]:
                part = source.read(min(65536, row["bytes"]+1-count))
                if not part:
                    break
                count += len(part)
                require(count <= row["bytes"], "continuation_payload_grew")
                hasher.update(part)
        require(count == row["bytes"] and hasher.hexdigest() == row["sha256"],
                "continuation_full_payload_digest")
    return rows


@contextmanager
def checked_archive(repository):
    path = repository/"research/cell_federation/memory_router_adapter/evidence/feedback-live-first-v1/EVIDENCE.zip"
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size == ARCHIVE_BYTES
                and stamp(before) == stamp(path.stat(follow_symlinks=False)),
                "continuation_original_archive_file")
        count, hasher = 0, hashlib.sha256()
        while count <= ARCHIVE_BYTES:
            part = os.read(descriptor, min(65536, ARCHIVE_BYTES+1-count))
            if not part:
                break
            count += len(part)
            require(count <= ARCHIVE_BYTES, "continuation_original_archive_grew")
            hasher.update(part)
        require(count == ARCHIVE_BYTES and hasher.hexdigest() == ARCHIVE_SHA,
                "continuation_original_archive_digest")
        os.lseek(descriptor, 0, os.SEEK_SET)
        with os.fdopen(descriptor, "rb", closefd=False) as source:
            with zipfile.ZipFile(source) as archive:
                rows = inventory(archive)
                yield archive, rows
        require(stamp(before) == stamp(os.fstat(descriptor))
                == stamp(path.stat(follow_symlinks=False)), "continuation_archive_replaced_or_changed")
    finally:
        os.close(descriptor)
