"""Small bounded original-byte helpers; no numerical imports."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import stat


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def parse(raw):
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, 'No duplicate original JSON key')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def sha(value):
    need(type(value) is str and re.fullmatch('[0-9a-f]{64}', value), 'Whole SHA256 identity')
    return value


def read(path, cap, expected=None, guard=lambda: None):
    p = Path(path)
    need(p.is_absolute() and p.resolve(strict=True) == p and not p.is_symlink(),
         'Canonical existing regular file, without path aliases')
    guard()
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, 'Finite complete single-link input')
        parts = []; size = 0
        while True:
            guard(); body = os.read(fd, min(1 << 20, cap + 1 - size))
            if not body:
                break
            size += len(body); need(size <= cap, 'Complete byte bound')
            parts.append(body)
        after = os.fstat(fd); named = os.stat(p, follow_symlinks=False)
    finally:
        os.close(fd)
    token = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
                       s.st_mtime_ns, s.st_ctime_ns)
    need(token(before) == token(after) == token(named) and size == before.st_size,
         'Stable exact descriptor, named inode and EOF')
    raw = b''.join(parts)
    if expected is not None:
        need(pin(raw) == expected, 'Whole original size and SHA256')
    return raw


def take(row, cap, guard=lambda: None):
    need(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}
         and type(row['bytes']) is int and 0 <= row['bytes'] <= cap, 'Actual file descriptor')
    sha(row['sha256'])
    return read(row['path'], cap, {k: row[k] for k in ('bytes', 'sha256')}, guard)


def inventory(root, expected_sha, guard=lambda: None):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root, 'Exact existing source root')
    raw = read(root / 'SOURCE_MANIFEST.json', 2 << 20, guard=guard)
    need(pin(raw)['sha256'] == sha(expected_sha), 'Whole frozen source manifest')
    manifest = parse(raw); files = manifest['files']
    need(type(files) is dict and 1 <= len(files) <= 1024, 'Finite whole source closure')
    total = len(raw)
    for name, wanted in files.items():
        p = PurePosixPath(name)
        need(str(p) == name and not p.is_absolute() and '..' not in p.parts and '\\' not in name,
             'Exact safe source member')
        total += len(read(root / name, 16 << 20, wanted, guard))
        need(total <= 64 << 20, 'Full source byte envelope')
    actual = set()
    for p in root.rglob('*'):
        guard(); need(not p.is_symlink(), 'No source link or hidden Python alias')
        if p.suffix == '.py' and p.is_file():
            actual.add(p.relative_to(root).as_posix())
    need(actual == {n for n in files if n.endswith('.py')}, 'All executable Python declared')
    return {'root': str(root), 'manifest': pin(raw), 'files': files, 'total_bytes': total}
