"""Standard-library original-byte helpers; no neural or scientific producer imports."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import stat
import struct
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def need(value, message):
    if not value:
        raise ValueError(message)


def parse(raw):
    def pairs(rows):
        result = {}
        for k, v in rows:
            need(k not in result, 'Duplicate JSON key')
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def file_identity(path):
    path = Path(path); before = path.stat(); digest = hashlib.sha256()
    need(path.resolve() == path and path.is_file() and not path.is_symlink()
         and stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'Canonical original regular file')
    with path.open('rb') as stream:
        while raw := stream.read(1024*1024):
            digest.update(raw)
    after = path.stat()
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(all(getattr(before, k) == getattr(after, k) for k in fields), 'Original changed while hashed')
    return dict(bytes=after.st_size, sha256=digest.hexdigest())


def write(path, value):
    path = Path(path); path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else canonical(value)
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return dict(bytes=len(raw), sha256=sha(raw))


class Original:
    def __init__(self, path, expected):
        self.path = Path(path); self.expected = expected
        need(file_identity(self.path) == expected, 'Original whole archive identity differs')
        self.zip = zipfile.ZipFile(self.path)
        infos = self.zip.infolist(); names = [row.filename for row in infos]
        need(len(names) == len(set(names)) and len(names) < 4500, 'Finite original ZIP namespace')
        need(all(row.compress_type == zipfile.ZIP_STORED and 0 <= row.file_size <= 4194304
                 and not row.filename.startswith('/') and '..' not in row.filename.split('/')
                 for row in infos), 'Original bounded stored ZIP members')
        self.reads = {}

    def read(self, name):
        raw = self.zip.read(name)  # stdlib checks the member CRC on complete read.
        identity = dict(bytes=len(raw), sha256=sha(raw))
        need(name not in self.reads or self.reads[name] == identity, 'Original member changed')
        self.reads[name] = identity
        return raw

    def json(self, name):
        return parse(self.read(name))

    def close(self):
        self.zip.close()
        need(file_identity(self.path) == self.expected, 'Original whole archive changed after diagnostic')


def load_readers(root, expected_manifest):
    root = Path(root); manifest_raw = (root/'NATURAL_AUDIT_SOURCE_MANIFEST.json').read_bytes()
    need(sha(manifest_raw) == expected_manifest, 'Frozen b86 reader manifest required')
    manifest = parse(manifest_raw)
    for name, expected in manifest['files'].items():
        need(file_identity(root/name) == expected, 'Frozen independent reader source changed')
    modules = []
    for name in ('audit_codec', 'audit_interval'):
        spec = importlib.util.spec_from_file_location('readonly_'+name, root/(name+'.py'))
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        modules.append(module)
    return *modules, manifest


def changes(left, right, path=''):
    """Complete structural difference list retained only in private artifacts."""
    if type(left) is not type(right):
        return [dict(path=path, fixed=left, trainable=right)]
    if isinstance(left, dict):
        result = []
        for key in sorted(set(left)|set(right)):
            if key not in left or key not in right:
                result.append(dict(path=path+'/'+key, fixed=left.get(key), trainable=right.get(key)))
            else:
                result.extend(changes(left[key], right[key], path+'/'+key))
        return result
    if isinstance(left, list):
        if len(left) != len(right):
            return [dict(path=path, fixed=left, trainable=right)]
        return [row for i, (a, b) in enumerate(zip(left, right))
                for row in changes(a, b, path+'/'+str(i))]
    return [] if left == right else [dict(path=path, fixed=left, trainable=right)]


def words(left_hex, right_hex, width=4):
    left, right = bytes.fromhex(left_hex), bytes.fromhex(right_hex)
    need(len(left) == len(right) and len(left) % width == 0, 'Equal complete represented-word shape')
    code = '<f' if width == 4 else '<d'; maximum = 0.0; differences = []
    for i in range(len(left)//width):
        a, b = left[i*width:(i+1)*width], right[i*width:(i+1)*width]
        av, bv = struct.unpack(code, a)[0], struct.unpack(code, b)[0]
        need(math.isfinite(av) and math.isfinite(bv), 'Finite saved represented words')
        if a != b:
            delta = abs(bv-av); maximum = max(maximum, delta)
            differences.append(dict(index=i, fixed_hex=a.hex(), trainable_hex=b.hex(),
                fixed_value=av, trainable_value=bv, absolute_difference=delta))
    return dict(total_words=len(left)//width, changed_word_count=len(differences),
        max_abs_difference=maximum, max_abs_difference_hex=maximum.hex(), differences=differences)
