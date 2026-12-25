"""Bounded immutable research IO; no entropy and no model operations."""
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path


def encoded(x):
    return (json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path, expected=None):
    path = Path(path)
    assert not path.is_symlink()
    before = path.stat()
    assert before.st_size <= 4*1024**2
    raw = path.read_bytes()
    after = path.stat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns)
    if expected is not None:
        assert pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, str(path)
    return raw


def load(path, expected=None):
    raw = read(path, expected)
    return json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)


def save(root, name, value, binary=False):
    raw = value if binary else encoded(value)
    if name.endswith('.gz') and raw[:2] != b'\x1f\x8b':
        raw = gzip.compress(raw, mtime=0)
    assert len(raw) <= 4*1024**2
    assert sum(p.stat().st_size for p in root.rglob('*') if p.is_file())+len(raw) <= 64*1024**2
    relative = Path(name)
    assert not relative.is_absolute() and '..' not in relative.parts
    path = root/relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(file=name, **pin(raw))


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj
