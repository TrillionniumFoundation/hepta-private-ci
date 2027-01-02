"""Bounded reversible output parts; failed writes never replay a buffered prefix."""
from io import BytesIO
from pathlib import Path
import hashlib
import json
import os
import stat
import tarfile
from machine_mix_common import (FILE_CAP, failure, require, keep_error,
                                close_preserving, secondary)
from saved_tensor_io import exact_json, identity, read_pinned, snapshot

PART = 4 * 1024 * 1024
RESULT_SLOTS = 8
RAW_SLOTS = 9


class Parts:
    def __init__(self, root, prefix, count, row):
        require(type(row) is dict and not row and prefix in ("RESULT", "RAW"),
                "fresh fixed multipart stream")
        self.root, self.prefix, self.count, self.row = Path(root), prefix, count, row
        self.fd = None
        self.part = None
        self.digest = hashlib.sha256()
        self.part_digest = None
        self.failed = False
        row.update(status="STARTED", slots=count, parts=[], bytes_written=0,
                   prefix_sha256=self.digest.hexdigest(), first_error=None, secondary_errors=[])

    def _open(self):
        require(len(self.row["parts"]) < self.count, "fixed multipart capacity")
        name = self.prefix + ("%02d" % len(self.row["parts"])) + ".part"
        self.part = dict(name=name, status="STARTED", bytes_written=0, first_error=None,
                         secondary_errors=[], prefix_sha256=hashlib.sha256().hexdigest())
        self.row["parts"].append(self.part)
        self.fd = os.open(self.root / name,
                          os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.part_digest = hashlib.sha256()

    def _finish_part(self, primary=None):
        if self.fd is None:
            return
        fd, self.fd = self.fd, None
        row, local = self.part, primary
        try:
            os.fsync(fd)
            row["file_fsync_completed"] = True
            expected = dict(bytes=row["bytes_written"], sha256=self.part_digest.hexdigest())
            row["readback"] = {}
            read_pinned(self.root / row["name"], expected, row["readback"])
            row.update(status="COMPLETE", pin=expected)
        except BaseException as error:
            keep_error(row, "part_finalize", error)
            row["status"] = "FAILED"
            if local is None:
                local = error
        finally:
            try:
                close_preserving(fd, local, row, "part_close")
            except BaseException as error:
                keep_error(row, "part_close", error)
                row["status"] = "FAILED"
                if local is None:
                    local = error
        if local is not None and primary is None:
            raise local

    def write(self, raw):
        try:
            require(not self.failed, "multipart sink already failed")
            require(type(raw) is bytes, "byte stream output")
            require(self.row["bytes_written"] + len(raw) <= self.count * PART,
                    "complete multipart byte cap")
            offset = 0
            while offset < len(raw):
                if self.fd is None:
                    self._open()
                take = min(len(raw) - offset, PART - self.part["bytes_written"], 65536)
                written = os.write(self.fd, raw[offset:offset + take])
                if written <= 0:
                    raise OSError("nonprogressing multipart write")
                fragment = raw[offset:offset + written]
                self.digest.update(fragment)
                self.part_digest.update(fragment)
                offset += written
                self.row["bytes_written"] += written
                self.part["bytes_written"] += written
                self.row["prefix_sha256"] = self.digest.hexdigest()
                self.part["prefix_sha256"] = self.part_digest.hexdigest()
                if self.part["bytes_written"] == PART:
                    self._finish_part()
            return len(raw)
        except BaseException as error:
            self.failed = True
            self.row["status"] = "FAILED"
            keep_error(self.row, "part_write", error)
            raise

    def flush(self):
        if self.failed:
            return
        if self.fd is not None:
            os.fsync(self.fd)

    def finish(self):
        require(not self.failed, "failed stream cannot become complete")
        try:
            self._finish_part()
            used = len(self.row["parts"])
            # Empty fixed suffixes are created only after the entire logical stream.
            while len(self.row["parts"]) < self.count:
                self._open()
                self._finish_part()
            parent = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            primary = None
            try:
                os.fsync(parent)
            except BaseException as error:
                primary = error
                raise
            finally:
                close_preserving(parent, primary, self.row, "multipart_parent_close")
            self.row.update(status="COMPLETE", logical_parts=used,
                            whole=dict(bytes=self.row["bytes_written"], sha256=self.digest.hexdigest()),
                            all_parts_readback=True)
            return self.row["whole"]
        except BaseException as error:
            self.failed = True
            self.row["status"] = "FAILED"
            keep_error(self.row, "stream_finalize", error)
            raise

    def abort(self, primary):
        self.failed = True
        self.row["status"] = "FAILED"
        keep_error(self.row, "stream_abort", primary)
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try:
                os.fsync(fd)
            except BaseException as error:
                secondary(self.row, "failed_part_fsync", error)
            close_preserving(fd, primary, self.row, "failed_part_close")


def write_report(root, value, row):
    sink = Parts(root, "RESULT", RESULT_SLOTS, row)
    try:
        encoder = json.JSONEncoder(default=exact_json, sort_keys=True, separators=(",", ":"),
                                   ensure_ascii=True, allow_nan=False)
        for text in encoder.iterencode(value):
            sink.write(text.encode("ascii"))
        sink.write(b"\n")
        return sink.finish()
    except BaseException as error:
        sink.abort(error)
        raise


def read_actual(path, row):
    descriptor, primary = None, None
    pieces = []
    row.update(status="STARTED", path=str(path), bytes_read=0)
    try:
        first = path.lstat()
        row["before"] = snapshot(first)
        require(stat.S_ISREG(first.st_mode) and first.st_uid == os.getuid()
                and first.st_nlink == 1 and stat.S_IMODE(first.st_mode) == 0o600
                and first.st_size <= FILE_CAP, "owned actual raw artifact")
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        require(snapshot(os.fstat(descriptor)) == row["before"], "same raw file at open")
        while True:
            part = os.read(descriptor, min(65536, FILE_CAP + 1 - row["bytes_read"]))
            if not part:
                break
            pieces.append(part)
            row["bytes_read"] += len(part)
            require(row["bytes_read"] <= FILE_CAP, "actual artifact cap")
        raw = b"".join(pieces)
        row.update(observed=identity(raw), after=snapshot(os.fstat(descriptor)),
                   path_after=snapshot(path.lstat()))
        require(len(raw) == first.st_size and row["after"] == row["before"] == row["path_after"],
                "complete actual raw artifact read")
        row["status"] = "COMPLETE"
        return raw
    except BaseException as error:
        primary = error
        row.update(status="FAILED", first_error=failure(error), retained_prefix=b"".join(pieces))
        raise
    finally:
        if descriptor is not None:
            close_preserving(descriptor, primary, row, "actual_raw_close")


def archive_raw(root, raw_root, row):
    row.update(status="STARTED", members=[], stream={}, current=None, secondary_errors=[])
    sink = Parts(root, "RAW", RAW_SLOTS, row["stream"])
    archive = None
    primary = None
    try:
        paths = sorted(Path(raw_root).iterdir())
        require(len(paths) <= 65 and all(p.name.endswith(".bin") or p.name == "EVENTS.jsonl"
                                        for p in paths), "bounded actual raw directory inventory")
        total = 0
        archive = tarfile.open(fileobj=sink, mode="w|", format=tarfile.USTAR_FORMAT)
        for path in paths:
            member = dict(name=path.name, read={}, added=False)
            row["members"].append(member)
            row["current"] = member
            raw = read_actual(path, member["read"])
            total += len(raw)
            require(total <= 34 * 1024 * 1024, "actual raw plus event byte capacity")
            info = tarfile.TarInfo(path.name)
            info.size, info.mode, info.mtime = len(raw), 0o600, 0
            info.uid = info.gid = 0
            archive.addfile(info, BytesIO(raw))
            member["added"] = True
            row["current"] = None
        archive.close()
        archive = None
        sink.finish()
        row.update(status="COMPLETE", total_member_bytes=total,
                   includes_actual_failed_prefix_files=True, format="USTAR")
    except BaseException as error:
        primary = error
        row.update(status="FAILED", first_error=failure(error))
        sink.abort(error)
        raise
    finally:
        if archive is not None:
            try:
                archive.close()
            except BaseException as error:
                secondary(row, "tar_close", error)
                if primary is None:
                    raise
