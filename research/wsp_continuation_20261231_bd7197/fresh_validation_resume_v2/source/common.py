"""Metadata-only helpers shared by the separately identified continuation adapter."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

EXECUTION_ID = 'bd719729-fresh-positive-continuation-v2-LOCAL-once'
ORIGINAL_FREEZE = 'e96353ebd4d1bfd0827a2dd044996b892b168192393637ba0f8b74d5b9d4491a'
MODULE = 'tools.hcsn.posterior_nonnegative_validation_20261231_bd7197'
OWN_FILES = ('common.py', 'prepare.py', 'continuation.py', 'owner.py', 'launcher.py', 'PROTOCOL_ZH.md')


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_bytes())


def durable_json(path, value, exclusive=False):
    path = Path(path)
    data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    target = path if exclusive else path.with_name(path.name + '.pending')
    with target.open('xb' if exclusive else 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if not exclusive:
        os.replace(target, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if path.read_bytes() != data:
        raise RuntimeError('Durable JSON readback mismatch')


def environment():
    return dict(python=platform.python_version(), numpy=importlib.metadata.version('numpy'),
                scipy=importlib.metadata.version('scipy'), machine=platform.machine(),
                byteorder=sys.byteorder, python_executable=sys.executable)


def check_freeze(path, expected_sha):
    if digest(path) != expected_sha:
        raise ValueError('Continuation freeze SHA changed')
    f = read_json(path)
    if f['execution_id'] != EXECUTION_ID or f['original_source_freeze_sha256'] != ORIGINAL_FREEZE:
        raise ValueError('Unexpected execution identity')
    for item in f['bound_files']:
        p = Path(item['path'])
        if p.is_symlink() or not p.is_file() or p.stat().st_size != item['bytes'] or digest(p) != item['sha256']:
            raise ValueError('Frozen byte identity changed: ' + str(p))
    e = environment()
    if any(e[k] != f['environment'][k] for k in ('python', 'numpy', 'scipy', 'machine', 'byteorder', 'python_executable')):
        raise ValueError('Execution environment changed')
    return f


def check_review(path, expected_sha, freeze_sha):
    if digest(path) != expected_sha:
        raise ValueError('Independent review SHA changed')
    r = read_json(path)
    if r.get('review_pass') is not True or r.get('freeze_sha256') != freeze_sha:
        raise ValueError('Independent source/ownership review is not admitted')
    return r
