"""Non-seekable ZIP_STORED volumes for the private CPU600 file-size limit."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

MIB = 1024**2
PART_BYTES = 4*MIB
PART_COUNT = 24
RAW_BYTES = 183*MIB//2
ZIP_BYTES = 187*MIB//2
HEADER_BYTES = 2*MIB
MAX_FILES = 4500
NAME_BYTES = 128
EMPTY_SHA = hashlib.sha256(b'').hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def relative(name):
    if (not isinstance(name, str) or not name.isascii() or len(name.encode()) > NAME_BYTES
            or name.startswith('/') or any(p in ('', '.', '..') for p in name.split('/'))):
        raise ValueError('Bounded ASCII relative member name required')
    return name


def identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def regular(path, cap):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_uid != os.geteuid() or info.st_mode & 0o077
            or not 0 <= info.st_size <= cap):
        raise ValueError('Bounded private single-link regular file required')
    return info


class VolumeSink:
    """Append-only global ZIP stream; no volume ever exceeds its file cap."""
    def __init__(self, directory, part_bytes=PART_BYTES, part_count=PART_COUNT,
                 total_cap=ZIP_BYTES):
        self.root = Path(directory)
        if (self.root.resolve() != self.root or not self.root.is_dir()
                or not 0 < part_bytes <= PART_BYTES or not 1 <= part_count <= PART_COUNT
                or not 0 < total_cap <= min(ZIP_BYTES, part_bytes*part_count)):
            raise ValueError('Fresh bounded volume sink required')
        self.part_bytes, self.total_cap = part_bytes, total_cap
        self.names = ['natural-result-%02d.zip.part' % i for i in range(part_count)]
        for name in self.names:
            fd = os.open(self.root/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            os.close(fd)
        self.index, self.position, self.total = 0, 0, 0
        self.stream, self.closed, self.digest = None, False, hashlib.sha256()

    def tell(self):
        return self.total

    def seekable(self):
        return False

    def seek(self, *_args):
        raise io.UnsupportedOperation('ZIP volumes are never seekable')

    def writable(self):
        return not self.closed

    def write(self, body):
        if self.closed:
            raise ValueError('Volume stream is closed')
        view = memoryview(body)
        length = len(view)
        if self.total+length > self.total_cap:
            raise ValueError('Complete streamed ZIP budget exceeded')
        written = 0
        while written < length:
            if self.position == self.part_bytes:
                self.flush()
                self.stream.close()
                self.stream = None
                self.index += 1
                self.position = 0
            if self.index >= len(self.names):
                raise ValueError('Volume count exceeded')
            if self.stream is None:
                path = self.root/self.names[self.index]
                if regular(path, 0).st_size != 0:
                    raise ValueError('Unused volume placeholder changed')
                fd = os.open(path, os.O_WRONLY | os.O_NOFOLLOW)
                self.stream = os.fdopen(fd, 'wb', buffering=0)
            take = min(length-written, self.part_bytes-self.position)
            block = view[written:written+take]
            count = self.stream.write(block)
            if count != take:
                raise OSError('Short volume write; retain actual prefix')
            self.digest.update(block)
            self.position += take
            self.total += take
            written += take
        return length

    def flush(self):
        if self.stream is not None:
            self.stream.flush()
            os.fsync(self.stream.fileno())

    def close(self):
        if not self.closed:
            self.flush()
            if self.stream is not None:
                self.stream.close()
                self.stream = None
            self.closed = True

    def describe(self):
        if not self.closed:
            raise ValueError('Close the stream before recording its identity')
        parts = []
        aggregate = hashlib.sha256()
        total = 0
        for name in self.names:
            path = self.root/name
            before = regular(path, self.part_bytes)
            digest = hashlib.sha256()
            with path.open('rb') as stream:
                while body := stream.read(65536):
                    digest.update(body)
                    aggregate.update(body)
                    total += len(body)
            if identity(before) != identity(regular(path, self.part_bytes)):
                raise ValueError('Output volume changed during identity readback')
            parts.append(dict(name=name, bytes=before.st_size, sha256=digest.hexdigest(),
                              empty_placeholder=before.st_size == 0))
        if total != self.total or aggregate.hexdigest() != self.digest.hexdigest():
            raise ValueError('Streamed ZIP and actual volume bytes differ')
        return dict(parts=parts, archive_bytes=total, archive_sha256=aggregate.hexdigest(),
                    used_parts=sum(p['bytes'] > 0 for p in parts),
                    empty_placeholders=sum(p['empty_placeholder'] for p in parts))


def walk_error(error):
    raise error


def inventory(root):
    root = Path(root)
    if root.resolve() != root or not root.is_dir():
        raise ValueError('Canonical retained raw output directory required')
    files = {}
    directories = 0
    for parent, children, names in os.walk(root, followlinks=False, onerror=walk_error):
        directories += 1
        if directories > MAX_FILES or len(files)+len(names) > MAX_FILES:
            raise ValueError('Raw directory count exceeds retained contract')
        for name in children:
            if not stat.S_ISDIR((Path(parent)/name).lstat().st_mode):
                raise ValueError('Raw directory symlink or special node forbidden')
        for name in names:
            path = Path(parent)/name
            key = relative(path.relative_to(root).as_posix())
            files[key] = identity(regular(path, PART_BYTES))
    if sum(row[4] for row in files.values()) > RAW_BYTES:
        raise ValueError('Raw directory byte budget exceeded')
    return dict(sorted(files.items()))


def pack_directory(root, sink):
    """Retain every actual raw file, including an interrupted Store file."""
    root = Path(root)
    initial = inventory(root)
    members = []
    with zipfile.ZipFile(sink, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        archive.comment = b''
        for name, observed in initial.items():
            path = root/name
            if identity(regular(path, PART_BYTES)) != observed:
                raise ValueError('Raw file changed before archive read')
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o600) << 16
            item.compress_type = zipfile.ZIP_STORED
            item.extra = b''
            item.comment = b''
            item.file_size = observed[4]
            digest, length = hashlib.sha256(), 0
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, 'rb') as source, archive.open(item, 'w', force_zip64=False) as target:
                if identity(os.fstat(source.fileno())) != observed:
                    raise ValueError('Raw file changed before opened read')
                while block := source.read(65536):
                    digest.update(block)
                    length += len(block)
                    if length > observed[4]:
                        raise ValueError('Raw file grew during archive read')
                    target.write(block)
                if identity(os.fstat(source.fileno())) != observed:
                    raise ValueError('Raw file changed during archive read')
            if length != observed[4] or identity(regular(path, PART_BYTES)) != observed:
                raise ValueError('Raw file byte count/stat changed during archive read')
            members.append(dict(name=name, bytes=length, sha256=digest.hexdigest()))
    if inventory(root) != initial:
        raise ValueError('Raw directory changed during full archive pass')
    raw_bytes = sum(row['bytes'] for row in members)
    header = sink.tell()-raw_bytes
    bound = len(members)*(30+16+46+2*NAME_BYTES)+22
    if not 0 <= header <= bound < HEADER_BYTES:
        raise ValueError('Non-seekable ZIP header bound differs')
    return dict(raw_files=len(members), raw_bytes=raw_bytes, zip_header_bytes=header,
                zip_header_bound_bytes=bound, actual_raw_inventory_sha256=hashlib.sha256(
                    canonical(members)).hexdigest(), interrupted_files_included=True)
