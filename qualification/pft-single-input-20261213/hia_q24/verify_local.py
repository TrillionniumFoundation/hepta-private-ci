"""Finite, independent execution of a retained HIA ELF; no code generation."""
import argparse
import ctypes
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
SCALE = 1 << 24
LO, HI = -(1 << 63), (1 << 63) - 1
BINARY_SHA = '88e8ed37e46c563da27d809dbd013b42b2581ad4b3c42a679a493d3cfd031160'
WORKLOAD_SHA = 'cd57e6363682d3fdb096685bee4e92dcef6990dfe17b3181efe445dbc4fb02bd'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def oracle(args):
    a, b, c = args
    assert all(type(x) is int and LO <= x <= HI for x in args)
    total = a + b
    scaled = c * SCALE
    assert LO <= total <= HI and LO <= scaled <= HI
    value = total + scaled
    assert LO <= value <= HI
    return (abs(value) // SCALE) * (-1 if value < 0 else 1)


def cases():
    raw = (ROOT / 'workload_compact.json').read_bytes()
    assert sha(raw) == WORKLOAD_SHA
    original = json.loads(raw)['cases']
    assert len(original) == 312
    rows = []
    for i, item in enumerate(original):
        assert item['function'] == 'finalize'
        value = oracle(item['arguments'])
        assert item['expected'] == {'status': 'returned', 'values': [value]}
        rows.append(('original', i, item['arguments']))
    values = [LO, LO + 1, -(1 << 53) - 1, -SCALE - 1, -SCALE,
              -1, 0, 1, SCALE - 1, SCALE, SCALE + 1, (1 << 53) + 1, HI - 1, HI]
    edge = [[v, 0, 0] for v in values] + [[0, v, 0] for v in values]
    edge += [[0, 0, -(1 << 39)], [0, 0, -(1 << 39) + 1],
             [0, 0, -1], [0, 0, 0], [0, 0, 1], [0, 0, (1 << 39) - 1],
             [HI, -SCALE, 1], [LO, SCALE, -1]]
    assert len(edge) == 36
    rows.extend(('edge', i, a) for i, a in enumerate(edge))
    rng = random.Random(609124)
    for i in range(256):
        a = [rng.randint(-(1 << 61), 1 << 61),
             rng.randint(-(1 << 61), 1 << 61),
             rng.randint(-(1 << 35), 1 << 35)]
        oracle(a)
        rows.append(('random', i, a))
    assert len(rows) == 604
    return rows


TRAPS = [
    ('left_right_positive_overflow', [HI, 1, 0]),
    ('left_right_negative_overflow', [LO, -1, 0]),
    ('bias_positive_overflow', [0, 0, 1 << 39]),
    ('bias_negative_overflow', [0, 0, -(1 << 39) - 1]),
    ('total_positive_overflow', [HI, 0, 1]),
    ('total_negative_overflow', [LO, 0, -1]),
    ('positive_intermediate_cancellation', [HI, 1, -1]),
    ('negative_intermediate_cancellation', [LO, -1, 1]),
]


def native():
    assert platform.system() == 'Linux' and platform.machine() == 'x86_64'
    raw = (ROOT / 'finalize.so').read_bytes()
    assert sha(raw) == BINARY_SHA
    lib = ctypes.CDLL(str(ROOT / 'finalize.so'))
    f = lib.finalize
    f.argtypes = [ctypes.c_int64, ctypes.c_int64, ctypes.c_int64]
    f.restype = ctypes.c_int64
    return lib, f


def limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))


def worker(trap_index):
    limits()
    lib, f = native()
    if trap_index is not None:
        label, args = TRAPS[trap_index]
        value = f(*args)
        print(json.dumps({'unexpected_normal_return': value, 'label': label}))
        return 3
    records = []
    for kind, index, args in cases():
        expected = oracle(args)
        actual = f(*args)
        records.append({'kind': kind, 'index': index,
                        'arguments': [str(x) for x in args],
                        'expected': str(expected), 'actual': str(actual),
                        'matched': actual == expected})
    result = {'complete': True, 'records': records,
              'passed': all(x['matched'] for x in records)}
    print(json.dumps(result, separators=(',', ':')))
    return 0 if result['passed'] else 1


def campaign():
    script = Path(__file__).resolve()
    freeze = {n: sha((ROOT / n).read_bytes()) for n in
              ['verify_local.py', 'LOCAL_PROTOCOL.md', 'canonical_core.json',
               'workload_compact.json', 'finalize.so', 'finalize.o']}
    inputs = [{'kind': k, 'index': i, 'arguments': [str(v) for v in a]}
              for k, i, a in cases()]
    input_hash = sha(json.dumps(inputs, sort_keys=True, separators=(',', ':')).encode())
    started = time.monotonic()
    proc = subprocess.run([sys.executable, '-I', '-B', str(script), '--worker'],
                          capture_output=True, timeout=30)
    (ROOT / 'local_execution.stdout').write_bytes(proc.stdout)
    (ROOT / 'local_execution.stderr').write_bytes(proc.stderr)
    parsed = json.loads(proc.stdout) if proc.returncode == 0 else None
    positives = bool(parsed and parsed.get('complete') and parsed.get('passed')
                     and len(parsed.get('records', [])) == 604)
    archive = gzip.compress(proc.stdout, mtime=0)
    (ROOT / 'local_execution.records.json.gz').write_bytes(archive)
    traps = []
    for i, (name, args) in enumerate(TRAPS):
        child = subprocess.run([sys.executable, '-I', '-B', str(script), '--trap', str(i)],
                               capture_output=True, timeout=30)
        traps.append({'name': name, 'arguments': [str(x) for x in args],
                      'returncode': child.returncode,
                      'expected_returncode': -signal.SIGABRT,
                      'stdout_hex': child.stdout.hex(), 'stderr_hex': child.stderr.hex(),
                      'passed': child.returncode == -signal.SIGABRT})
    result = {
        'schema': 'pft-hia-finalizer-local-execution-v1',
        'source_and_input_sha256': freeze, 'input_cases_sha256': input_hash,
        'runtime': {'python': platform.python_version(), 'system': platform.system(),
                    'machine': platform.machine(), 'libc': platform.libc_ver()},
        'positive_child_returncode': proc.returncode, 'positive_passed': positives,
        'positive_counts': {'original': 312, 'edge': 36, 'random': 256},
        'positive_stdout_sha256': sha(proc.stdout),
        'positive_stderr_sha256': sha(proc.stderr),
        'records_gzip_sha256': sha(archive), 'records_gzip_bytes': len(archive),
        'trap_records': traps, 'passed': positives and all(x['passed'] for x in traps),
        'campaign_wall_seconds': time.monotonic() - started,
        'scope': 'finite local execution of retained HIA ELF; no model, speedup, or all-input proof',
        'remote_service_reexecuted': False, 'production_adoption': False,
    }
    (ROOT / 'local_execution.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--trap', type=int)
    args = parser.parse_args()
    raise SystemExit(worker(args.trap) if args.worker or args.trap is not None else campaign())
