"""Bounded, create-only saved-byte reader infrastructure; no subprocess/network."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import signal
import stat
import struct
import time
import zipfile
from bounded_archive import CappedFile
from inert_json import parse_json

MiB = 1 << 20
ARCHIVE_CAP, MEMBER_CAP, OUTPUT_CAP = 52 * (1 << 30), 256 * MiB, 3 * (1 << 30)
MEMBER_COUNT_CAP, WORK_SECONDS, CLOSE_SECONDS = 900256, 14400, 1800


def require(condition, message):
    if not condition: raise ValueError(message)


def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False,
                      ensure_ascii=True).encode('ascii')
def json_bytes(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False,
                      ensure_ascii=True).encode('ascii') + b'\n'
def same(a, b):
    """Exact saved words; only JSON list/tuple projection is identified.

    Cross-capture aliases are not claimed. Each individual graph is separately
    validated with its original references and array/byte node identities.
    """
    from saved_words import WordArray, WordScalar
    if type(a) in (list, tuple) and type(b) in (list, tuple):
        return len(a) == len(b) and all(same(x,y) for x,y in zip(a,b))
    if type(a) is not type(b): return False
    if type(a) is dict: return set(a) == set(b) and all(same(a[k],b[k]) for k in a)
    if type(a) is float: return struct.pack('<d',a) == struct.pack('<d',b)
    if type(a) is WordArray:
        return (a.dtype,a.shape,a.order,a.raw) == (b.dtype,b.shape,b.order,b.raw)
    if type(a) is WordScalar: return a.dtype == b.dtype and a.raw == b.raw
    return a == b
def token(s): return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_nlink,
                       s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def safe_name(name):
    require(type(name) is str and len(name.encode('utf8')) <= 512 and '\\' not in name
            and '\x00' not in name, 'Bounded portable member name')
    p = PurePosixPath(name)
    require(not p.is_absolute() and name == p.as_posix()
            and all(x not in ('', '.', '..') for x in p.parts), 'Canonical relative member')
    return name


class Deadline:
    def __init__(self):
        self.start = time.monotonic(); self.end = None
        signal.signal(signal.SIGALRM, self.alarm)
        signal.signal(signal.SIGXCPU, self.alarm)
        signal.setitimer(signal.ITIMER_REAL, WORK_SECONDS)
    def alarm(self, signum, frame):
        if self.end is not None: os._exit(124)
        self.close(); raise TimeoutError('Saved-reader work deadline; closing armed first')
    def close(self):
        if self.end is None:
            self.end = min(self.start + WORK_SECONDS + CLOSE_SECONDS,
                           time.monotonic() + CLOSE_SECONDS)
        signal.signal(signal.SIGALRM, lambda a, b: os._exit(124))
        signal.signal(signal.SIGXCPU, lambda a, b: os._exit(124))
        self.check(); signal.setitimer(signal.ITIMER_REAL, max(.001, self.end-time.monotonic()))
    def check(self):
        if self.end is not None:
            if time.monotonic() >= self.end: os._exit(124)
        elif time.monotonic() >= self.start + WORK_SECONDS:
            self.close(); raise TimeoutError('Saved-reader work deadline')


def directory(path, exclusive=False):
    p = Path(path)
    if exclusive: p.mkdir(mode=0o700, parents=False, exist_ok=False)
    else: p.mkdir(mode=0o700, parents=False, exist_ok=True)
    s = p.lstat()
    require(stat.S_ISDIR(s.st_mode) and not p.is_symlink() and s.st_uid == os.getuid(),
            'Owned nonsymlink output directory')
    sync_dir(p); sync_dir(p.parent)
    return p


def sync_dir(p):
    fd = os.open(str(p), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)


def open_regular(path, cap):
    p = Path(path)
    require(p.is_absolute(), 'Absolute original path')
    for parent in (p.parent, *p.parents):
        require(not parent.is_symlink(), 'No symlink in original path')
    fd = os.open(str(p), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        s = os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.getuid()
                and 0 <= s.st_size <= cap, 'Owned single-link regular bounded original')
        return os.fdopen(fd, 'rb'), token(s)
    except BaseException: os.close(fd); raise


def read_file(path, cap, check, expected=None):
    f, before = open_regular(path, cap)
    with f:
        out = bytearray()
        while True:
            check(); b = f.read(min(1 << 20, cap + 1 - len(out)))
            if not b: break
            out.extend(b); require(len(out) <= cap, 'Complete file cap')
        require(token(os.fstat(f.fileno())) == before and len(out) == before[5], 'Stable complete original EOF')
    raw = bytes(out)
    require(token(Path(path).stat()) == before, 'Original pathname still names the fully read descriptor')
    if expected is not None:
        require(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'Expected original full pin')
    return raw


class Writer:
    def __init__(self, root, check):
        self.root = directory(root, exclusive=True); self.check = check; self.total = 0; self.files = {}
        self.reserved_bytes=0;self.reserved_names=set()
    def write(self, name, raw):
        self.check(); safe_name(name)
        require(type(raw) is bytes and len(raw)<=MEMBER_CAP and self.reserved_bytes+len(raw)<=OUTPUT_CAP
                and name not in self.reserved_names and len(self.reserved_names)<8192
                and len(PurePosixPath(name).parts)<=8,'Nonrefundable bounded create-only output including partial failures')
        self.reserved_bytes+=len(raw);self.reserved_names.add(name)
        p = self.root / name
        current = self.root
        for part in PurePosixPath(name).parts[:-1]:
            child = current / part
            if not child.exists(): directory(child, exclusive=True)
            else:
                st = child.lstat()
                require(stat.S_ISDIR(st.st_mode) and not child.is_symlink() and st.st_uid == os.getuid(), 'Owned existing output parent')
            current = child
        fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            at = 0
            while at < len(raw):
                self.check(); n = os.write(fd, raw[at:at+(1 << 20)])
                require(n > 0, 'Progressing durable write'); at += n
            os.fsync(fd)
        finally: os.close(fd)
        sync_dir(p.parent)
        actual = read_file(p, MEMBER_CAP, self.check, pin(raw))
        require(actual == raw, 'Full output readback before ACK')
        self.total += len(raw); self.files[name] = pin(raw)
        return self.files[name]
    def json(self, name, value): return self.write(name, json_bytes(value))


class Archive:
    def __init__(self, path, expected, report, check):
        self.path, self.check = Path(path), check
        self.report=report
        self.f, self.before = open_regular(path, ARCHIVE_CAP)
        self.used = set(); self.hashes = {}; self.closed = False
        try:
            h = hashlib.sha256(); size = 0
            while True:
                check(); b = self.f.read(1 << 20)
                if not b: break
                h.update(b); size += len(b)
            require({'bytes': size, 'sha256': h.hexdigest()} == expected, 'Whole stable archive SHA/size')
            self.f.seek(-22, os.SEEK_END); eocd = self.f.read(22)
            require(eocd[:4] == b'PK\x05\x06' and eocd[-2:] == b'\0\0', 'Exact EOCD; no tail/comment')
            self.f.seek(0); self.z = zipfile.ZipFile(self.f)
            infos = self.z.infolist()
            require(0 < len(infos) <= MEMBER_COUNT_CAP and not self.z.comment, 'Bounded complete ZIP namespace')
            self.infos = {}
            for info in infos:
                check(); name = safe_name(info.filename)
                require(name not in self.infos and not info.is_dir() and not info.flag_bits & 1
                        and info.compress_type == zipfile.ZIP_STORED
                        and info.file_size == info.compress_size and info.file_size <= MEMBER_CAP
                        and stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG), 'Original regular ZIP_STORED member')
                self.infos[name] = info
            require(infos[0].header_offset == 0, 'No prepended archive')
            require(set(report['members']) == set(self.infos) and report['member_count'] == len(infos)
                    and report['passed'] is True and report['full_member_sha_and_eof_crc_checked'] is True
                    and report['compression'] == 'ZIP_STORED'
                    and {k: report[k] for k in ('bytes', 'sha256')} == expected
                    and report['path'] == str(path), 'Exact producer archive report')
            total = 0
            for name in self.infos:
                check(); value = self._stream_pin(name); total += value['bytes']
                require(value == report['members'][name], 'Every original member SHA/CRC/EOF')
                self.hashes[name] = value
            require(total <= ARCHIVE_CAP, 'Bounded full expanded archive')
            self.expanded_bytes = total; self.stable()
        except BaseException:
            self.f.close(); raise
    def _stream_pin(self, name):
        h = hashlib.sha256(); size = 0
        with self.z.open(name) as f:
            while True:
                self.check(); b = f.read(1 << 20)
                if not b: break
                h.update(b); size += len(b)
                require(size <= self.infos[name].file_size, 'ZIP member exact upper size')
        require(size == self.infos[name].file_size, 'Complete ZIP member EOF/CRC')
        return {'bytes': size, 'sha256': h.hexdigest()}
    def raw(self, name):
        self.check(); require(name in self.infos, 'Declared original member')
        with self.z.open(name) as f: raw = f.read(MEMBER_CAP + 1)
        require(pin(raw) == self.hashes[name], 'Stable member bytes')
        self.used.add(name); return raw
    def json(self, name): return parse_json(self.raw(name))
    def stable(self):
        require(token(os.fstat(self.f.fileno())) == self.before == token(self.path.stat()), 'Original archive descriptor and path unchanged')
    def close(self):
        if not self.closed:
            self.stable(); self.z.close(); self.f.close(); self.closed = True


def seal_output(writer, path, check):
    require(not Path(path).exists(), 'New reader archive only')
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as f:
            bounded=CappedFile(f,OUTPUT_CAP+16*MiB)
            with zipfile.ZipFile(bounded, 'w', compression=zipfile.ZIP_STORED) as z:
                for name in sorted(writer.files):
                    check(); raw = read_file(writer.root/name, MEMBER_CAP, check, writer.files[name])
                    info = zipfile.ZipInfo(name, (2026, 12, 25, 0, 0, 0)); info.external_attr = 0o100600 << 16
                    z.writestr(info, raw)
            f.flush(); os.fsync(f.fileno())
        sync_dir(Path(path).parent)
        f, before = open_regular(path, OUTPUT_CAP + 16*MiB)
        with f:
            digest = hashlib.sha256(); size = 0
            while True:
                check(); block = f.read(MiB)
                if not block: break
                digest.update(block); size += len(block)
            require(token(os.fstat(f.fileno())) == before and size == before[5], 'Stable full reader archive EOF')
        report = {'path': str(path), 'bytes': size, 'sha256': digest.hexdigest(), 'members': writer.files, 'member_count': len(writer.files),
                  'passed': True, 'full_member_sha_and_eof_crc_checked': True, 'compression': 'ZIP_STORED'}
        with zipfile.ZipFile(path) as z:
            require(set(z.namelist()) == set(writer.files), 'Reader archive full namespace')
            for name in writer.files:
                check(); require(pin(z.read(name)) == writer.files[name], 'Reader archive member CRC/SHA/EOF')
        return report
    except BaseException: raise


class ScopeArchive:
    """Read-only namespace view; never rewrites any archived source or graph."""
    def __init__(self, archive, prefix):
        safe_name(prefix); self.parent, self.prefix = archive, prefix.rstrip('/')+'/'
        self.infos = {n[len(self.prefix):]:v for n,v in archive.infos.items() if n.startswith(self.prefix)}
        self.hashes = {n[len(self.prefix):]:v for n,v in archive.hashes.items() if n.startswith(self.prefix)}
        require(self.infos, 'Existing actual retention namespace')
    def raw(self, name): return self.parent.raw(self.prefix+safe_name(name))
    def json(self, name): return parse_json(self.raw(name))
