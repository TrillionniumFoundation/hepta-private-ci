"""Bounded create-only files and streamed archive preservation; no science."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import os
import stat
import zipfile

CHUNK = 1 << 20
MAX_FILES = 12000
MAX_RAW = 2 << 30
MAX_ARCHIVE = 768 << 20


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def directory_sync(path):
    fd = os.open(Path(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def mkdir_new(path):
    path = Path(path)
    path.mkdir(exist_ok=False)
    directory_sync(path)
    directory_sync(path.parent)
    return path


def words_json(value):
    if type(value) is Fraction:
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if type(value) is float:
        # Small reports retain exact binary64 display as well as JSON number.
        import math
        if not math.isfinite(value):
            import struct
            return {'nonfinite_f64le': struct.pack('<d', value).hex()}
        return value
    if type(value) is tuple or type(value) is list:
        return [words_json(x) for x in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):
            raise TypeError('Small JSON report requires explicit string keys')
        return {k: words_json(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError('Complete typed graphs belong in fixed_evidence, not JSON projection')


def compact(value):
    return (json.dumps(words_json(value), sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode()


def read_exact(path, cap, expected=None):
    path = Path(path)
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > cap:
        raise ValueError('Bounded regular original file required')
    with path.open('rb') as stream:
        raw = stream.read(cap + 1)
        if len(raw) > cap or stream.read(1):
            raise ValueError('File exceeds its fixed cap')
    if len(raw) != st.st_size:
        raise ValueError('Original file size changed during read')
    if expected is not None and identity(raw) != expected:
        raise ValueError('Original complete size/SHA mismatch: ' + str(path))
    return raw


def stream_identity(path, cap):
    path = Path(path)
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > cap:
        raise ValueError('Bounded regular stream required')
    digest = hashlib.sha256()
    total = 0
    with path.open('rb') as stream:
        while True:
            chunk = stream.read(CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if total > cap:
                raise ValueError('Stream byte cap')
            digest.update(chunk)
    if total != st.st_size:
        raise ValueError('Stream changed while reading')
    return {'bytes': total, 'sha256': digest.hexdigest()}


def write_new(path, raw, cap=16 << 20):
    path = Path(path)
    if type(raw) is not bytes or len(raw) > cap:
        raise ValueError('Bounded complete immutable bytes')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory_sync(path.parent)
    if path.lstat().st_nlink != 1:
        raise ValueError('New file must retain a single final namespace link')
    if read_exact(path, cap, identity(raw)) != raw:
        raise OSError('Full written bytes changed')
    return identity(raw)


def write_json(path, value, cap=16 << 20):
    return write_new(path, compact(value), cap)


def manifest(root, max_files=MAX_FILES, max_raw=MAX_RAW):
    root = Path(root)
    files = {}
    total = 0
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('No evidence symlinks')
        if path.is_dir():
            continue
        if len(files) >= max_files:
            raise ValueError('Fixed archive member cap')
        pin = stream_identity(path, max_raw)
        total += pin['bytes']
        if total > max_raw:
            raise ValueError('Fixed total preserved source/evidence cap')
        files[path.relative_to(root).as_posix()] = pin
    return {'files': files, 'total_bytes': total, 'members': len(files)}


def archive(root, destination, max_bytes=MAX_ARCHIVE):
    root, destination = Path(root), Path(destination)
    before = manifest(root)
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED,
                         compresslevel=3, allowZip64=True) as writer:
        for name, pin in before['files'].items():
            digest = hashlib.sha256()
            count = 0
            with (root / name).open('rb') as inp, writer.open(name, 'w', force_zip64=True) as out:
                while True:
                    block = inp.read(CHUNK)
                    if not block:
                        break
                    count += len(block)
                    digest.update(block)
                    out.write(block)
            if {'bytes': count, 'sha256': digest.hexdigest()} != pin:
                raise ValueError('Preserved member changed during ZIP write')
            if destination.stat().st_size > max_bytes:
                raise ValueError('Fixed archive byte cap')
    with destination.open('rb') as stream:
        os.fsync(stream.fileno())
    directory_sync(destination.parent)
    archive_pin = stream_identity(destination, max_bytes)
    with zipfile.ZipFile(destination) as reader:
        infos = reader.infolist()
        names = [i.filename for i in infos]
        if len(names) != len(set(names)) or set(names) != set(before['files']):
            raise ValueError('Exact complete ZIP members')
        for info in infos:
            if info.is_dir() or info.flag_bits & 1:
                raise ValueError('No ignored/encrypted archive members')
            digest = hashlib.sha256()
            count = 0
            with reader.open(info) as stream:
                while True:
                    block = stream.read(CHUNK)
                    if not block:
                        break
                    count += len(block)
                    digest.update(block)
            if {'bytes': count, 'sha256': digest.hexdigest()} != before['files'][info.filename]:
                raise ValueError('Full ZIP member SHA/CRC/EOF readback failed')
    if manifest(root) != before:
        raise ValueError('Evidence changed after streamed archive readback')
    return {'archive': archive_pin, 'members': before['members'],
            'raw_bytes': before['total_bytes'], 'file_manifest': before,
            'all_member_SHA_CRC_EOF_verified': True}
