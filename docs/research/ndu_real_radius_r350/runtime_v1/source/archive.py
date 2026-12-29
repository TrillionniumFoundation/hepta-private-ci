"""One bounded archive of named originals; no scanning, splitting, or scientific calls."""
import gzip
import hashlib
import io
import os
from pathlib import Path
import stat
import tarfile
import time
from evidence import metadata
from protocol import canonical, pin, FINAL_SECONDS

ARCHIVE_LIMIT = 4 * 1024 * 1024 - 1
READ_LIMIT = 64 * 1024 * 1024


def read_known(path, limit, record_error):
    fd, primary, data = None, None, None
    before = after = None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= limit:
            raise ValueError("named file bound or type")
        chunks, remaining = [], before.st_size
        while remaining:
            block = os.read(fd, min(65536, remaining))
            if not block:
                raise EOFError("named file short read")
            chunks.append(block)
            remaining -= len(block)
        data = b"".join(chunks)
        after = os.fstat(fd)
        if metadata(before) != metadata(after):
            raise ValueError("named file changed during read")
    except BaseException as error:
        record_error(error, "read-known:" + str(path))
        primary = error, error.__traceback__
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                record_error(error, "close-read-known:" + str(path))
                if primary is None:
                    primary = error, error.__traceback__
    if primary is not None:
        error, tb = primary
        raise error.with_traceback(tb)
    return data, {"before": metadata(before), "after": metadata(after)}


class BoundedWriter:
    def __init__(self, fd, started):
        self.fd, self.started, self.written = fd, started, 0
        self.digest = hashlib.sha256()

    def write(self, data):
        if time.monotonic() > self.started + FINAL_SECONDS:
            raise TimeoutError("archive deadline")
        if self.written + len(data) > ARCHIVE_LIMIT:
            raise ValueError("single archive cap; no split fallback")
        offset = 0
        while offset < len(data):
            count = os.write(self.fd, data[offset:])
            if not 0 < count <= len(data) - offset:
                raise OSError("archive short-write stalled")
            self.digest.update(data[offset:offset + count])
            self.written += count
            offset += count
        return len(data)

    def flush(self):
        os.fsync(self.fd)

    def tell(self):
        return self.written


def note_cleanup(cleanup, label, field, confirmed, evidence, primary):
    try:
        cleanup.append({"object": label, field: confirmed})
    except BaseException as error:
        evidence.cleanup_recording_incomplete = True
        evidence.record_error(error, "archive-cleanup-record")
        if primary is None:
            primary = error, error.__traceback__
    return primary


def build_archive(work_root, destination, entries, started, evidence):
    named, manifest, missing = [], [], []
    total_read = 0
    for row in entries:
        if time.monotonic() > started + FINAL_SECONDS:
            raise TimeoutError("archive input deadline")
        name = row["name"]
        path = Path(work_root) / name
        if not path.exists():
            if not row.get("complete", True):
                missing.append({"name": name, "reason": "creation was attempted but file is absent"})
                continue
            raise FileNotFoundError(str(path))
        data, identity = read_known(path, ARCHIVE_LIMIT, evidence.record_error)
        total_read += len(data)
        if total_read > READ_LIMIT:
            raise ValueError("archive named read budget")
        actual = pin(data)
        if row.get("complete", True) and actual != {"bytes": row["bytes"], "sha256": row["sha256"]}:
            raise ValueError("complete original changed before collection")
        named.append((name, data))
        manifest.append({"name": name, **actual, "metadata": identity,
                         "producer_complete": row.get("complete", True),
                         "expected": {k: row[k] for k in ("bytes", "sha256")}})
    index = canonical({"schema": "hepta.r350.archive-index.v1", "files": manifest,
                       "missing_attempts": missing, "read_bytes": total_read,
                       "index_excludes_itself": True, "no_scientific_replay": True})
    if len(index) >= ARCHIVE_LIMIT:
        raise ValueError("archive index limit")
    named.append(("ARCHIVE_INDEX.json", index))
    fd, writer, compressor, archive, primary = None, None, None, None, None
    cleanup = []
    try:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        writer = BoundedWriter(fd, started)
        compressor = gzip.GzipFile(filename="", mode="wb", compresslevel=6,
                                   fileobj=writer, mtime=0)
        archive = tarfile.open(mode="w", fileobj=compressor, format=tarfile.USTAR_FORMAT)
        for name, data in named:
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime, info.uid, info.gid = len(data), 0o600, 0, 0, 0
            archive.addfile(info, io.BytesIO(data))
    except BaseException as error:
        evidence.record_error(error, "archive-body")
        primary = error, error.__traceback__
    finally:
        for label, obj in (("tar", archive), ("gzip", compressor)):
            if obj is not None:
                closed = False
                try:
                    obj.close()
                    closed = True
                except BaseException as error:
                    evidence.record_error(error, "archive-close:" + label)
                    if primary is None:
                        primary = error, error.__traceback__
                primary = note_cleanup(cleanup, label, "close_confirmed", closed, evidence, primary)
        if fd is not None:
            synced = False
            try:
                os.fsync(fd)
                synced = True
            except BaseException as error:
                evidence.record_error(error, "archive-fsync")
                if primary is None:
                    primary = error, error.__traceback__
            primary = note_cleanup(cleanup, "fd", "fsync_confirmed", synced, evidence, primary)
            closed = False
            try:
                os.close(fd)
                closed = True
            except BaseException as error:
                evidence.record_error(error, "archive-fd-close")
                if primary is None:
                    primary = error, error.__traceback__
            primary = note_cleanup(cleanup, "fd", "close_confirmed", closed, evidence, primary)
    if primary is not None:
        error, tb = primary
        raise error.with_traceback(tb)
    return {"path": str(destination), "bytes": writer.written,
            "sha256": writer.digest.hexdigest(), "members": len(named),
            "original_read_bytes": total_read, "index": pin(index), "cleanup": cleanup}
