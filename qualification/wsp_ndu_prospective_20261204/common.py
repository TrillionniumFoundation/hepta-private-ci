"""Shared plan binding and encoding for the once-only prospective challenge."""
if not __debug__:
    raise RuntimeError('Assertions are required; optimized Python is not supported.')

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def save(path, value):
    with Path(path).open('xb') as file:
        file.write(encode(value))


def plan(filename='PLAN.json'):
    raw = (ROOT/filename).read_bytes()
    result = json.loads(raw)
    for relative, identity in result['input_files'].items():
        data = (ROOT/relative).read_bytes()
        assert len(data) == identity['bytes'] and sha(data) == identity['sha256'], relative
    return result, sha(raw)


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT/relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result
