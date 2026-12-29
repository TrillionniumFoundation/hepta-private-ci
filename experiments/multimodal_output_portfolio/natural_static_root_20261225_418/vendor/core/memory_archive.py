"""Incremental uncompressed USTAR originals in exact 4 MiB artifact parts.

All parts exist before the first scientific record. Complete committed records
remain recoverable even if the native hard deadline prevents a final index.
"""
import hashlib
import json
import os
from pathlib import Path
import tarfile

PART_BYTES = 4 << 20
PART_COUNT = 20
ARCHIVE_CAP = 80 << 20


class OriginalJournal:
    def __init__(self, prefix):
        self.prefix = Path(prefix)
        self.prefix.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.paths = tuple(Path(str(prefix)+f".part{i+1:02d}") for i in range(PART_COUNT))
        for path in self.paths:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            os.close(fd)
        self.total, self.records, self.raw_bytes, self.names = 0, 0, 0, set()

    def append(self, raw):
        if self.total+len(raw) > ARCHIVE_CAP:
            raise ValueError("Declared uncompressed archive cap")
        offset = 0
        while offset < len(raw):
            part = self.total//PART_BYTES
            amount = min(len(raw)-offset, PART_BYTES-self.total % PART_BYTES)
            fd = os.open(self.paths[part], os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
            with os.fdopen(fd, "ab") as stream:
                if stream.write(raw[offset:offset+amount]) != amount:
                    raise OSError("Short original journal append")
                stream.flush()
                os.fsync(stream.fileno())
            self.total += amount
            offset += amount

    def add(self, name, raw):
        relative = Path(name)
        if (name in self.names or relative.is_absolute() or ".." in relative.parts
                or len(name.encode("ascii")) > 160 or self.records >= 6000
                or self.raw_bytes+len(raw) > 72 << 20):
            raise ValueError("Prospective complete original journal extent")
        # <=72 MiB raw + 6000*(512 header+511 padding)+1024 terminator
        # is 81,636,496 bytes, strictly below the 80 MiB artifact cap.
        header = tarfile.TarInfo(name)
        header.size, header.mode, header.mtime = len(raw), 0o600, 0
        record = header.tobuf(format=tarfile.USTAR_FORMAT)+raw+b"\0"*((-len(raw)) % 512)
        self.append(record)
        self.names.add(name)
        self.records += 1
        self.raw_bytes += len(raw)

    def finish(self, store):
        if set(store.files) != self.names or "FILE_MANIFEST.json" not in self.names:
            raise ValueError("Every sealed original must be committed to the journal")
        self.append(b"\0"*1024)
        records, digest = [], hashlib.sha256()
        for path in self.paths:
            raw = path.read_bytes()
            digest.update(raw)
            records.append({"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        index = {"archive_bytes": self.total, "archive_sha256": digest.hexdigest(),
            "format": "USTAR", "compression": "none", "members": self.records,
            "raw_bytes": self.raw_bytes, "parts": records, "all_committed_originals_retained": True,
            "source_file_manifest": store.files["FILE_MANIFEST.json"],
            "failure_prefix": "FAILURE.json" in store.files}
        raw = (json.dumps(index, indent=2, sort_keys=True)+"\n").encode()
        fd = os.open(str(self.prefix)+".index.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return index
