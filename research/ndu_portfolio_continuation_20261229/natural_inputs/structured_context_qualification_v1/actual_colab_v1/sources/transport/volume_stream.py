"""Stream one logical ZIP into fixed bounded ZIP volumes, never a large disk ZIP."""
import bisect
import hashlib
import io
import os
from pathlib import Path
import stat
import zipfile

FILE_CAP = 4 * 1024 * 1024
FRAGMENT_BYTES = FILE_CAP - 4096
READ_CHUNK = 1024 * 1024
TOTAL_VOLUMES = 28
USER_CAP = 88 * 1024 * 1024
LOGICAL_CAP = USER_CAP - FILE_CAP - TOTAL_VOLUMES * 4096
ARCHIVE_INPUT_CAP = 128 * 1024 * 1024


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def relative(name):
    p = Path(name)
    if not name or p.is_absolute() or ".." in p.parts or str(p) != name:
        raise ValueError("canonical archive member name")
    return p


def file_identity(path, maximum=FILE_CAP):
    path = Path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= maximum:
        raise ValueError("bounded unique regular file: " + str(path))
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(READ_CHUNK), b""):
            size += len(block)
            if size > maximum:
                raise ValueError("file grew past bound")
            digest.update(block)
    after = path.lstat()
    if size != before.st_size or (before.st_size, before.st_mtime_ns, before.st_ino) != (
            after.st_size, after.st_mtime_ns, after.st_ino):
        raise ValueError("file changed during bounded read")
    return dict(bytes=size, sha256=digest.hexdigest())


def failure(error, scope):
    return dict(scope=scope, type=type(error).__name__, message=str(error)[:1024])


class LogicalBudget:
    """Reserve the entire 4 MiB manifest and 4096 bytes per volume up front."""
    def __init__(self, maximum=LOGICAL_CAP):
        if type(maximum) is not int or not 0 <= maximum <= LOGICAL_CAP:
            raise ValueError("fixed inclusive logical byte budget")
        self.maximum, self.used = maximum, 0

    def reserve(self, size):
        if self.used + size > self.maximum:
            raise ValueError("shared inclusive delivery budget exhausted")
        self.used += size


class FixedVolumeWriter:
    """Non-seekable ZIP output; accepted bytes form one immutable logical prefix."""
    def __init__(self, artifacts, prefix, count, budget):
        if count not in (4, 24) or prefix not in ("training_public", "training_private"):
            raise ValueError("fixed volume layout")
        self.root, self.prefix, self.count, self.budget = Path(artifacts), prefix, count, budget
        self.buffer, self.digest = bytearray(), hashlib.sha256()
        self.position = self.index = self.persisted = 0
        self.records, self.errors = [], []
        self.finished = self.broken = False

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        raise OSError("logical ZIP output is non-seekable")

    def flush(self):
        return None

    def write(self, raw):
        if self.finished or self.broken:
            raise ValueError("closed or failed logical ZIP stream")
        view = memoryview(raw).cast("B")
        size = len(view)
        if self.position + size > self.count * FRAGMENT_BYTES:
            raise ValueError("fixed same-job volume count exhausted")
        self.budget.reserve(size)
        self.digest.update(view)
        self.position += size
        offset = 0
        while offset < size:
            length = min(FRAGMENT_BYTES - len(self.buffer), size - offset)
            self.buffer.extend(view[offset:offset + length])
            offset += length
            if len(self.buffer) == FRAGMENT_BYTES:
                fragment = bytes(self.buffer)
                self.buffer.clear()
                self._emit(fragment)
        return size

    def _emit(self, fragment):
        index = self.index
        if index >= self.count:
            raise ValueError("fixed output count")
        self.index += 1
        path = self.root / ("%s.volume%02d.zip" % (self.prefix, index))
        try:
            with path.open("xb") as stream:
                os.chmod(path, 0o600)
                with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as output:
                    if fragment:
                        info = zipfile.ZipInfo("fragment.bin", (1980, 1, 1, 0, 0, 0))
                        info.compress_type, info.external_attr = zipfile.ZIP_STORED, 0o600 << 16
                        output.writestr(info, fragment)
                stream.flush()
                os.fsync(stream.fileno())
            pin = file_identity(path)
            with zipfile.ZipFile(path) as check:
                if check.namelist() != (["fragment.bin"] if fragment else []):
                    raise ValueError("volume inventory")
                returned = check.read("fragment.bin") if fragment else b""
            if returned != fragment:
                raise ValueError("volume fragment CRC/SHA/bytes")
            self.records.append(dict(file=path.name, **pin, used=bool(fragment),
                original_offset=self.persisted if fragment else None,
                original_fragment=identity(fragment) if fragment else None,
                empty_volume_is_transport_metadata_not_scientific_evidence=not bool(fragment)))
            self.persisted += len(fragment)
        except BaseException as error:
            self.broken = True
            self.errors.append(failure(error, "volume:" + path.name))
            raise

    def finish(self):
        if self.finished:
            raise ValueError("finish is not retried")
        self.finished = True
        if self.buffer and not self.broken:
            fragment = bytes(self.buffer)
            self.buffer.clear()
            try:
                self._emit(fragment)
            except BaseException:
                pass
        while self.index < self.count:
            try:
                self._emit(b"")
            except BaseException:
                pass
        original = dict(bytes=self.position, sha256=self.digest.hexdigest())
        return dict(logical_original=original, original_full_zip_materialized=False,
            original_member_files_retained=True, accepted_stream_bytes=self.position,
            persisted_fragment_bytes=self.persisted, volumes=self.records,
            fixed_volume_count=self.count, fits_fixed_volume_count=self.position <= self.count * FRAGMENT_BYTES,
            reassembly_verified=False, reassembled_identity=None, errors=list(self.errors))


class VolumeReader(io.RawIOBase):
    """Seekable logical view; at most one bounded fragment is cached in memory."""
    def __init__(self, artifacts, prefix, count, rows, expected):
        super().__init__()
        if count not in (4, 24) or prefix not in ("training_public", "training_private") or len(rows) != count:
            raise ValueError("fixed ordered volume count")
        self.root, self.rows, self.starts, self.used_rows = Path(artifacts), rows, [], []
        self.position, self.size, self.cache_index, self.cache = 0, 0, None, b""
        digest, unused = hashlib.sha256(), False
        for index, row in enumerate(rows):
            name = "%s.volume%02d.zip" % (prefix, index)
            if row["file"] != name or type(row["used"]) is not bool:
                raise ValueError("fixed ordered volume name")
            raw = self._read_volume(row)
            if row["used"]:
                if unused or row["original_offset"] != self.size:
                    raise ValueError("contiguous logical byte prefix")
                self.starts.append(self.size)
                self.used_rows.append(row)
            else:
                unused = True
                if row["original_offset"] is not None or row["original_fragment"] is not None:
                    raise ValueError("unused volume identity")
            digest.update(raw)
            self.size += len(raw)
        self.identity = dict(bytes=self.size, sha256=digest.hexdigest())
        if self.identity != expected:
            raise ValueError("logical archive identity differs from accepted stream")

    def _read_volume(self, row):
        path = self.root / row["file"]
        if file_identity(path) != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("volume exact identity")
        with zipfile.ZipFile(path) as archive:
            if archive.namelist() != (["fragment.bin"] if row["used"] else []):
                raise ValueError("volume member inventory")
            if not row["used"]:
                return b""
            info = archive.getinfo("fragment.bin")
            if not 0 < info.file_size <= FRAGMENT_BYTES or info.compress_type != zipfile.ZIP_STORED:
                raise ValueError("bounded stored fragment")
            raw = archive.read(info)
        if identity(raw) != row["original_fragment"]:
            raise ValueError("fragment exact identity")
        return raw

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        position = offset + (0 if whence == 0 else self.position if whence == 1 else self.size if whence == 2 else -10**30)
        if not 0 <= position <= self.size:
            raise ValueError("bounded logical ZIP seek")
        self.position = position
        return position

    def read(self, size=-1):
        length = self.size - self.position if size < 0 else min(size, self.size - self.position)
        if length > FILE_CAP:
            raise ValueError("bounded logical archive read")
        result = bytearray()
        while length:
            index = bisect.bisect_right(self.starts, self.position) - 1
            if index < 0:
                raise ValueError("logical offset outside volume coverage")
            if self.cache_index != index:
                self.cache = self._read_volume(self.used_rows[index])
                self.cache_index = index
            offset = self.position - self.starts[index]
            take = min(length, len(self.cache) - offset)
            if take <= 0:
                raise ValueError("logical volume made no progress")
            result.extend(self.cache[offset:offset + take])
            self.position += take
            length -= take
        return bytes(result)


def verify_members(reader, metadata, destination=None):
    if len(metadata) > 256 or sum(row["bytes"] for row in metadata.values()) > ARCHIVE_INPUT_CAP:
        raise ValueError("bounded archive inventory")
    with zipfile.ZipFile(reader) as archive:
        if len(archive.infolist()) != len(metadata) or set(archive.namelist()) != set(metadata):
            raise ValueError("exact logical ZIP member inventory")
        for name, expected in sorted(metadata.items()):
            relative(name)
            info = archive.getinfo(name)
            if info.is_dir() or stat.S_ISLNK(info.external_attr >> 16) or info.file_size != expected["bytes"] or not 0 <= info.file_size <= FILE_CAP:
                raise ValueError("bounded regular logical ZIP member")
            output = None
            try:
                if destination is not None:
                    path = Path(destination) / name
                    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    output = path.open("xb")
                    os.chmod(path, 0o600)
                digest, size = hashlib.sha256(), 0
                with archive.open(info) as member:
                    for block in iter(lambda: member.read(READ_CHUNK), b""):
                        size += len(block)
                        if size > expected["bytes"]:
                            raise ValueError("member exceeded declared bytes")
                        digest.update(block)
                        if output is not None and output.write(block) != len(block):
                            raise OSError("short recovered member write")
                if dict(bytes=size, sha256=digest.hexdigest()) != expected:
                    raise ValueError("member differs from original")
                if output is not None:
                    output.flush()
                    os.fsync(output.fileno())
            finally:
                if output is not None:
                    output.close()
    return True


def stream_archive(artifacts, prefix, count, members, budget):
    metadata, errors, archive_complete, validated = {}, [], False, False
    writer, output = FixedVolumeWriter(artifacts, prefix, count, budget), None
    try:
        if len(members) > 256:
            raise ValueError("bounded archive inventory")
        for name, path in sorted(members.items()):
            relative(name)
            metadata[name] = file_identity(path)
        if sum(row["bytes"] for row in metadata.values()) > ARCHIVE_INPUT_CAP:
            raise ValueError("bounded archive aggregate input")
        output = zipfile.ZipFile(writer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6)
        for name, path in sorted(members.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o600 << 16
            info.file_size = metadata[name]["bytes"]
            digest, size = hashlib.sha256(), 0
            with Path(path).open("rb") as source, output.open(info, "w") as target:
                for block in iter(lambda: source.read(READ_CHUNK), b""):
                    size += len(block)
                    if size > metadata[name]["bytes"]:
                        raise ValueError("archive source grew")
                    digest.update(block)
                    if target.write(block) != len(block):
                        raise OSError("short archive member write")
            if dict(bytes=size, sha256=digest.hexdigest()) != metadata[name] or file_identity(path) != metadata[name]:
                raise ValueError("archive source identity changed")
        output.close()
        output = None
        archive_complete = True
    except BaseException as error:
        errors.append(failure(error, "archive"))
    finally:
        if output is not None:
            try:
                output.close()
            except BaseException as error:
                errors.append(failure(error, "archive_close"))
        delivery = writer.finish()
    errors.extend(delivery["errors"])
    try:
        reader = VolumeReader(artifacts, prefix, count, delivery["volumes"], delivery["logical_original"])
        delivery.update(reassembly_verified=True, reassembled_identity=reader.identity)
        if archive_complete:
            validated = verify_members(reader, metadata)
        reader.close()
    except BaseException as error:
        errors.append(failure(error, "logical_reassembly_or_member_check"))
    return dict(file=prefix + "_results.zip", logical_name_only=True,
        original_full_zip_materialized=False, original_member_files_retained=True,
        logical_archive_identity=delivery["logical_original"], members=metadata,
        archive_complete=archive_complete, crc_verified=validated, every_member_verified=validated,
        delivery=delivery, errors=errors)
