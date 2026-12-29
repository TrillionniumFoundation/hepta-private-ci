"""Bounded source/data I/O for the separate desktop provider; no ML imports."""
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import stat
import time
import zipfile

SHA = re.compile(r'[0-9a-f]{64}\Z')
REMOTE = Path('/data/HeptaRuntimeTasks/ndu-live-encoder-forward-29c21622-placement-v2')
SOURCE = REMOTE / 'source'


def need(ok, text):
    if not ok:
        raise ValueError(text)


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'Duplicate JSON field')
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: need(False, 'Nonfinite JSON number'))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def valid_pin(value):
    need(type(value) is dict and set(value) == {'bytes', 'sha256'}
         and type(value['bytes']) is int and value['bytes'] >= 0
         and type(value['sha256']) is str and SHA.fullmatch(value['sha256']), 'Exact typed file pin')
    return value


def path(value, directory=False):
    p = Path(value)
    need(p.is_absolute() and p.resolve() == p and not p.is_symlink(), 'Canonical nonsymlink path')
    need(all(not x.is_symlink() for x in p.parents), 'No ancestor symlink')
    if directory:
        need(p.is_dir(), 'Existing directory')
    return p


def token(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink, s.st_uid, s.st_gid)


def whole(value, expected=None, cap=2 << 30, check=lambda: None, retain=False):
    p = path(value)
    if expected is not None:
        valid_pin(expected)
    check()
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    chunks, size, digest = [], 0, sha256()
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap, 'Bounded regular original')
        while True:
            check()
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                break
            size += len(chunk); digest.update(chunk)
            need(size <= cap, 'Whole original cap')
            if retain:
                chunks.append(chunk)
        b = os.fstat(fd)
    finally:
        os.close(fd)
    need(token(a) == token(b) == token(p.stat()) and size == a.st_size, 'Stable original through full EOF')
    result = {'bytes': size, 'sha256': digest.hexdigest()}
    need(expected is None or result == expected, 'Full original size and SHA')
    return b''.join(chunks) if retain else result


def read(value, cap=1 << 20, expected=None, check=lambda: None):
    return whole(value, expected=expected, cap=cap, check=check, retain=True)


def external(record, cap=1 << 20, check=lambda: None):
    need(type(record) is dict and set(record) == {'path', 'bytes', 'sha256'}, 'Complete original descriptor')
    return read(record['path'], cap, {k: record[k] for k in ('bytes', 'sha256')}, check)


def fsyncdir(value):
    fd = os.open(value, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir(value):
    p = path(value)
    need(p.parent.is_dir() and not p.exists(), 'Create-only owned directory with existing parent')
    p.mkdir(mode=0o700)
    fsyncdir(p.parent); fsyncdir(p)
    return p


def write(value, raw, cap=8 << 20, check=lambda: None):
    check(); need(type(raw) is bytes and len(raw) <= cap, 'Bounded complete output')
    p = path(value)
    need(p.parent.is_dir(), 'Output parent already created')
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            check(); n = os.write(fd, raw[offset:offset+(1 << 20)])
            need(n > 0, 'Progress writing original'); offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read(p, cap, check=check) == raw, 'Complete output readback before acknowledgement')
    fsyncdir(p.parent)
    return {'path': str(p), **pin(raw)}


class WorkExpired(BaseException):
    pass


class Budget:
    def __init__(self, work, close, start=None):
        self.start = time.monotonic() if start is None else start
        self.work = work; self.close_seconds = close
        self.total = self.start + work + close; self.deadline = self.start + work
        self.closing = False; self.expired = False
        signal.signal(signal.SIGALRM, self.alarm); self.arm()

    def arm(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            self.alarm(None, None)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, self.deadline-time.monotonic()))

    def close(self):
        if not self.closing:
            self.closing = True
            self.deadline = min(self.total, time.monotonic()+self.close_seconds)
            self.arm()
        self.check()

    def alarm(self, *_):
        if self.closing:
            if time.monotonic() >= self.deadline:
                os._exit(124)
            self.arm(); return
        self.expired = True; self.close()
        raise WorkExpired('Fixed preparation work deadline; no retry')

    def check(self):
        if time.monotonic() >= self.deadline:
            self.alarm(None, None)

    def work_check(self):
        if self.expired or self.closing:
            raise WorkExpired('No preparation work after closing begins')
        self.check()


def source(root, expected_sha, check=lambda: None):
    root = path(root, True)
    raw = read(root/'SOURCE_MANIFEST.json', 2 << 20, check=check)
    need(type(expected_sha) is str and SHA.fullmatch(expected_sha) and pin(raw)['sha256'] == expected_sha,
         'Externally pinned complete source manifest')
    mf = parse(raw)
    need(mf['schema'] == 'ndu.encoder-projection-port.portable.sources.v1', 'Inherited portable library source schema')
    total = 0
    for name, record in mf['files'].items():
        p = PurePosixPath(name)
        need(not p.is_absolute() and str(p) == name and '..' not in p.parts and '\\' not in name,
             'Safe complete source member')
        result = whole(root/name, record, 4 << 20, check)
        total += result['bytes']; need(total <= 16 << 20, 'Complete source byte bound')
    return {'manifest': pin(raw), 'files': mf['files']}


def resources(memory_bytes):
    rows = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        parts = line.split()
        if parts and parts[0] in ('MemAvailable:', 'MemTotal:', 'SwapFree:'):
            rows[parts[0][:-1]] = int(parts[1]) * 1024
    need(rows.get('MemAvailable', 0) >= memory_bytes, 'Current desktop memory admission')
    return rows


def archive(root, target, cap, check):
    members = sorted(p for p in root.rglob('*') if p.is_file())
    need(len(members) < 256 and not any(p.is_symlink() for p in members), 'Finite original metadata archive')
    rows = {p.relative_to(root).as_posix(): whole(p, cap=cap, check=check) for p in members}
    need(sum(p['bytes'] for p in rows.values()) <= cap-(1 << 20), 'Archive structure reserve')
    write(root/'FILE_MANIFEST.json', canonical({'schema':'ndu.desktop-projection.files.v1','files':rows}), 1 << 20, check)
    rows['FILE_MANIFEST.json'] = whole(root/'FILE_MANIFEST.json', cap=1 << 20, check=check)
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for name, wanted in rows.items():
            check(); info = zipfile.ZipInfo(name, date_time=(2026,1,1,0,0,0)); info.external_attr=(stat.S_IFREG|0o444)<<16
            with (root/name).open('rb') as a, z.open(info,'w') as b:
                h=sha256(); count=0
                while True:
                    check(); chunk=a.read(1 << 20)
                    if not chunk: break
                    b.write(chunk); h.update(chunk); count+=len(chunk)
                    need(Path(target).stat().st_size<=cap, 'Complete ZIP cap')
                need({'bytes':count,'sha256':h.hexdigest()}==wanted, 'Member unchanged while archived')
    fd=os.open(target,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    fsyncdir(Path(target).parent)
    result=whole(target,cap=cap,check=check)
    with zipfile.ZipFile(target) as z:
        need(z.namelist()==list(rows), 'Complete archive namespace')
        for name, wanted in rows.items():
            check(); need(pin(z.read(name))==wanted, 'Archive full CRC/EOF/SHA')
    return {'path':str(target),**result,'members':len(rows),'complete_readback':True}
