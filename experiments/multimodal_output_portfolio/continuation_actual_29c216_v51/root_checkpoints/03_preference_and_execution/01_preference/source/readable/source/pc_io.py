"""Bounded original bytes, exact EOF and streaming complete archives."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile
import pc_contract as C

def need(value, message):
    if not value:
        raise ValueError(message)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                       allow_nan=False) + '\n').encode('ascii')

def parse(raw, cap=2 << 20):
    need(type(raw) is bytes and 0 < len(raw) <= cap, 'Complete bounded JSON original')
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, 'No duplicate JSON key')
            out[k] = v
        return out
    def integer(s):
        need(len(s) <= 650, 'Bounded decimal integer')
        return int(s)
    def reject(s):
        raise ValueError('Nonfinite JSON token: ' + s)
    return json.loads(raw, object_pairs_hook=pairs, parse_int=integer, parse_constant=reject)

def sha(value):
    need(type(value) is str and len(value) == 64 and all(x in '0123456789abcdef' for x in value),
         'Canonical whole-byte SHA256')
    return value

def relative(name):
    p = PurePosixPath(name)
    need(type(name) is str and 0 < len(name.encode('utf8')) <= 512 and not p.is_absolute()
         and str(p) == name and all(x not in ('.', '..', '') for x in p.parts), 'Safe exact relative name')
    return p

def token(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def scan(path, cap, guard, *, body=False):
    guard(); path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, 'Canonical path without symlink ancestors')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
             'Bounded single-link regular file')
        h = hashlib.sha256(); parts = []; n = 0
        while True:
            guard(); b = os.read(fd, min(65536, cap + 1 - n))
            if not b:
                break
            n += len(b); need(n <= cap, 'Whole file byte cap')
            h.update(b)
            if body:
                parts.append(b)
        need(n == before.st_size and token(before) == token(os.fstat(fd)) == token(path.lstat()),
             'Exact EOF and descriptor/path identity before and after')
        return {'bytes': n, 'sha256': h.hexdigest()}, b''.join(parts) if body else None, token(before)
    finally:
        os.close(fd)

def read(path, cap, guard):
    return scan(path, cap, guard, body=True)[1]

def sync(path, guard):
    guard(); fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write(path, raw, cap, guard):
    need(type(raw) is bytes and len(raw) <= cap, 'Whole original write cap')
    guard(); fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        before = os.fstat(fd); at = 0
        while at < len(raw):
            guard(); n = os.write(fd, raw[at:at + 65536])
            need(n > 0, 'Write progress'); at += n
        os.fsync(fd)
        observed = os.fstat(fd)
        need((before.st_dev, before.st_ino) == (observed.st_dev, observed.st_ino), 'Same created descriptor')
    finally:
        os.close(fd)
    sync(path.parent, guard)
    actual, again, identity = scan(path, cap, guard, body=True)
    need(actual == pin(raw) and again == raw and identity == token(observed), 'Complete durable original ACK')
    return actual

def tree(root, cap, file_cap, guard):
    rows = {}; total = 0
    for parent, dirs, files in os.walk(root, followlinks=False):
        guard()
        for n in dirs:
            need(stat.S_ISDIR((Path(parent) / n).lstat().st_mode), 'No directory symlink')
        for n in files:
            guard(); p = Path(parent) / n; name = p.relative_to(root).as_posix(); relative(name)
            need(len(rows) < file_cap, 'Finite file set')
            row, _, _ = scan(p, cap, guard); total += row['bytes']
            need(total <= cap, 'Complete tree byte cap'); rows[name] = row
    return dict(sorted(rows.items()))

def source(root, expected, guard):
    raw = read(root / 'SOURCE_MANIFEST.json', 65536, guard)
    need(pin(raw)['sha256'] == sha(expected), 'Exact immutable source manifest')
    mf = parse(raw); files = mf['files']
    need(type(files) is dict and 1 <= len(files) <= 128, 'Bounded source closure')
    observed = tree(root, C.SOURCE_CAP, 129, guard)
    need(observed == dict(sorted(dict(files, **{'SOURCE_MANIFEST.json': pin(raw)}).items())),
         'All and only source bytes before/after')
    return {'manifest': pin(raw), 'files': observed}

def unpack(raw, cap, files_cap, per_file, guard):
    need(type(raw) is bytes and len(raw) <= cap, 'Bounded whole ZIP original')
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(0 < len(infos) <= files_cap and len({x.filename for x in infos}) == len(infos), 'Unique bounded ZIP set')
        need(sum(x.file_size for x in infos) <= cap, 'Complete expanded ZIP size')
        for info in infos:
            guard(); relative(info.filename)
            mode = (info.external_attr >> 16) & 0xffff
            need(not info.is_dir() and not stat.S_ISLNK(mode) and info.file_size <= per_file,
                 'Bounded non-link complete ZIP member')
            with z.open(info) as f:
                b = f.read(info.file_size + 1)
                need(len(b) == info.file_size and f.read(1) == b'', 'Every member CRC and exact EOF')
            result[info.filename] = b
    return result

def archive_files(destination, values, guard):
    """Values map safe names to (absolute original path, complete pin). Streaming."""
    need(len(values) <= C.MAX_RUN_FILES and sum(x[1]['bytes'] for x in values.values()) <= (656 << 20),
         'Complete two-caps-plus-metadata archive budget')
    with zipfile.ZipFile(destination, 'x', zipfile.ZIP_STORED) as z:
        for name, (path, wanted) in sorted(values.items()):
            guard(); relative(name)
            b = read(path, max(C.RECORD_CAP, C.SOURCE_CAP), guard)
            need(pin(b) == wanted, 'Original still matches archive input')
            z.writestr(name, b)
    fd = os.open(destination, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        guard(); os.fsync(fd)
    finally:
        os.close(fd)
    sync(destination.parent, guard)
    observed, _, stable = scan(destination, C.ARCHIVE_CAP, guard)
    with zipfile.ZipFile(destination) as z:
        need(z.namelist() == sorted(values), 'Exact complete archive set and order')
        for name, (path, wanted) in sorted(values.items()):
            guard()
            with z.open(name) as f:
                b = f.read(wanted['bytes'] + 1)
                need(len(b) == wanted['bytes'] and f.read(1) == b'', 'Every final member CRC/EOF')
            need(pin(b) == wanted and read(path, max(C.RECORD_CAP, C.SOURCE_CAP), guard) == b,
                 'Every final archived byte equals its standalone original')
    need(token(destination.lstat()) == stable, 'Archive stable throughout CRC/EOF readback')
    return dict(path=str(destination), **observed, members=len(values), full_readback=True)
