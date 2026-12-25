"""Pinned inputs and bounded durable writes for the prospective ROG epoch."""
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path, expected=None):
    path = Path(path)
    assert path.is_absolute() and not path.is_symlink()
    before = path.stat()
    assert path.is_file() and before.st_size <= 4*1024**2
    raw = path.read_bytes()
    after = path.stat()
    fields = ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')
    assert all(getattr(before, key) == getattr(after, key) for key in fields)
    if expected is not None:
        assert pin(raw) == {k: expected[k] for k in ('bytes','sha256')}, str(path)
    return raw


def load(path, expected=None):
    raw = read(path, expected)
    return json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)


def create(root, relative, value, binary=False):
    root = Path(root).resolve()
    relative = Path(relative)
    assert not relative.is_absolute() and '..' not in relative.parts
    path = root/relative
    raw = value if binary else encoded(value)
    if path.suffix == '.gz' and raw[:2] != b'\x1f\x8b':
        raw = gzip.compress(raw, mtime=0)
    assert len(raw) <= 4*1024**2
    used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
    assert used+len(raw) <= 64*1024**2, 'prospective epoch storage cap'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(file=str(relative), **pin(raw))


def limits(cpu=45, wall=60):
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        assert os.environ.get(key) == '1'
    assert len(os.sched_getaffinity(0)) == 1
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu+1))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,64))
    def expired(*unused):
        raise TimeoutError('fixed prospective child CPU/wall cap')
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(wall)


def interfaces(materials, expected, np):
    root = Path(materials).resolve()
    manifest = load(root/'MATERIALS_MANIFEST.json', expected)
    for name, identity in manifest.items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        read(root/name, identity)
    source = root/'fresh_interfaces_4304.py'
    spec = importlib.util.spec_from_file_location('frozen_prospective_interfaces', source)
    wrapper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrapper)
    I = wrapper.load_interfaces(np, root=root/'source_closure')
    family = load(root/'CONFIRMATION_MODELS.json')
    models = {name: load(root/entry['file'], entry) for name, entry in family['models'].items()}
    sys.path.insert(0, str(root/'evaluator'))
    return I, wrapper, models
