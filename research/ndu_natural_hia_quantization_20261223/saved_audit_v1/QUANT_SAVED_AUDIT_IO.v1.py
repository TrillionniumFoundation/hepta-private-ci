"""Exact saved-artifact arithmetic audit IO; no producer or numerical-library import."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import zipfile
from fractions import Fraction as F

CAP = 8 * 1024 * 1024
STATS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    need(type(raw) is bytes, 'Identity receives complete bytes')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def json_load(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            need(key not in out, 'Duplicate JSON key')
            out[key] = value
        return out
    def finite(token):
        value = float(token)
        need(math.isfinite(value), 'Nonfinite JSON number')
        return value
    def reject(token):
        raise ValueError('Nonfinite JSON constant: ' + token)
    return json.loads(raw, object_pairs_hook=unique, parse_float=finite, parse_constant=reject)


def render(value):
    if type(value) is F:
        return {'type': 'Fraction', 'numerator': str(value.numerator),
                'denominator': str(value.denominator)}
    if type(value) is tuple:
        return {'type': 'tuple', 'items': [render(v) for v in value]}
    if type(value) is float:
        need(math.isfinite(value), 'Finite retained float')
        return {'type': 'float', 'hex': value.hex()}
    if type(value) is list:
        return [render(v) for v in value]
    if type(value) is dict:
        need(all(type(k) is str for k in value), 'String JSON keys')
        return {k: render(v) for k, v in value.items()}
    need(value is None or type(value) in (str, int, bool), 'Explicit retained value kind')
    return value


def canonical(value):
    return (json.dumps(render(value), sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def decode(value, depth=0):
    need(depth <= 32, 'Bounded original JSON nesting')
    if type(value) is list:
        return [decode(v, depth + 1) for v in value]
    if type(value) is dict:
        if value.get('type') == 'Fraction':
            need(set(value) == {'type', 'numerator', 'denominator'}, 'Exact rational schema')
            n, d = value['numerator'], value['denominator']
            need(type(n) is str and type(d) is str and len(n) < 2048 and len(d) < 2048,
                 'Bounded rational strings')
            ni, di = int(n), int(d)
            need(str(ni) == n and str(di) == d and di > 0, 'Canonical rational integers')
            v = F(ni, di)
            need(v.numerator == ni and v.denominator == di, 'Reduced rational')
            return v
        if value.get('type') == 'tuple':
            need(set(value) == {'type', 'items'} and type(value['items']) is list,
                 'Exact tuple schema')
            return tuple(decode(v, depth + 1) for v in value['items'])
        if value.get('type') == 'float':
            need(set(value) == {'type', 'hex'} and type(value['hex']) is str,
                 'Exact float schema')
            v = float.fromhex(value['hex'])
            need(math.isfinite(v) and v.hex() == value['hex'], 'Canonical finite float')
            return v
        return {k: decode(v, depth + 1) for k, v in value.items()}
    need(value is None or type(value) in (str, int, bool), 'No untagged original floats')
    return value


def same(actual, expected, label):
    need(canonical(actual) == canonical(expected), 'Exact typed mismatch: ' + label)


def name_ok(name):
    return (type(name) is str and '\\' not in name and not name.startswith('/')
            and all(p not in ('', '.', '..') for p in name.split('/')))


def read(path, cap=CAP):
    path = Path(path).absolute()
    need(path.resolve() == path, 'No symlink original or parents')
    st = path.lstat()
    stamp = tuple(getattr(st, k) for k in STATS)
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and 0 <= st.st_size <= cap,
         'Bounded single-link regular original')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        need(tuple(getattr(os.fstat(f.fileno()), k) for k in STATS) == stamp,
             'Opened original identity')
        raw = f.read(cap + 1)
        need(tuple(getattr(os.fstat(f.fileno()), k) for k in STATS) == stamp,
             'Opened original unchanged')
    need(len(raw) == st.st_size and tuple(getattr(path.lstat(), k) for k in STATS) == stamp,
         'Complete unchanged original read')
    return raw, dict(identity(raw), stat=list(stamp))


def unzip(raw):
    need(len(raw) <= CAP, 'Bounded ZIP')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = z.infolist()
        names = [i.filename for i in rows]
        need(len(names) <= 512 and len(set(names)) == len(names), 'Unique bounded ZIP members')
        need(all(name_ok(n) for n in names), 'Safe member names')
        need(sum(i.file_size for i in rows) <= CAP, 'Bounded declared raw bytes')
        for i in rows:
            mode = (i.external_attr >> 16) & 0o170000
            need(not i.is_dir() and mode in (0, stat.S_IFREG) and not (i.flag_bits & 1),
                 'Regular unencrypted ZIP members')
        need(z.testzip() is None, 'Complete ZIP CRC')
        words = {i.filename: z.read(i) for i in rows}
        need(all(len(words[i.filename]) == i.file_size for i in rows), 'Full member length')
    return words


def inventory(root, excluded=()):
    files = {}
    def fail(error):
        raise error
    for parent, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        p = Path(parent)
        need(p.resolve() == p and stat.S_ISDIR(p.lstat().st_mode), 'Real output directory')
        need(all(stat.S_ISDIR((p / n).lstat().st_mode) for n in dirs), 'No symlink directories')
        for n in names:
            path = p / n
            rel = path.relative_to(root).as_posix()
            if rel not in excluded:
                raw, _ = read(path)
                files[rel] = identity(raw)
                need(len(files) <= 512 and sum(v['bytes'] for v in files.values()) <= CAP,
                     'Complete bounded namespace')
    return files


class Store:
    def __init__(self, root):
        self.root = Path(root).absolute()
        need(self.root.resolve() == self.root and not self.root.exists(),
             'New canonical audit output only')
        self.root.mkdir(mode=0o700, parents=False)
        self.attempts = {}
    def put(self, name, raw):
        need(name_ok(name) and type(raw) is bytes and name not in self.attempts,
             'Create-only retained bytes')
        self.attempts[name] = {'intended': identity(raw), 'created': False, 'durable': False}
        need(len(self.attempts) <= 512 and
             sum(v['intended']['bytes'] for v in self.attempts.values()) <= CAP,
             'Finite evidence budget')
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        need(path.parent.resolve() == path.parent, 'No symlink output parent')
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        self.attempts[name]['created'] = True
        with os.fdopen(fd, 'wb') as f:
            need(f.write(raw) == len(raw), 'Full original write')
            f.flush()
            os.fsync(f.fileno())
        need(read(path)[0] == raw, 'Full output readback')
        self.attempts[name]['durable'] = True
        return dict(name=name, **identity(raw))
    def json(self, name, value):
        return self.put(name, canonical(value))
    def package(self):
        files = inventory(self.root)
        self.json('AUDIT_OUTPUT_MANIFEST.private.json',
                  {'files': files, 'attempts': self.attempts.copy(),
                   'bytes': sum(v['bytes'] for v in files.values()),
                   'scope': 'Excludes own manifest, archive and later native receipts.'})
        files = inventory(self.root)
        path = self.root / 'AUDIT_ORIGINALS.private.zip'
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'w+b') as f:
            with zipfile.ZipFile(f, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for name in sorted(files):
                    raw, _ = read(self.root / name)
                    need(identity(raw) == files[name], 'Unchanged packaging original')
                    z.writestr(name, raw)
            f.flush()
            os.fsync(f.fileno())
        raw, _ = read(path)
        words = unzip(raw)
        need({n: identity(v) for n, v in words.items()} == files, 'Every audit ZIP original')
        need(inventory(self.root, ('AUDIT_ORIGINALS.private.zip',)) == files,
             'Final entire raw namespace')
        return dict(identity(raw), files=len(files), raw_bytes=sum(v['bytes'] for v in files.values()))
