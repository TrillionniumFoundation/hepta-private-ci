#!/usr/bin/env python3
"""One bounded local readback; preserve complete process streams and source pins."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
BASE = Path('/workspace/scratch/29c21622cfa1')


def raw_json(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def create(path, raw):
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise IOError('Own file readback')


def source_pins():
    rows = []
    manifest = json.loads((ROOT / 'SOURCE_MANIFEST.json').read_text())
    for item in manifest['members']:
        raw = (ROOT / item['name']).read_bytes()
        row = {'name': item['name'], 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        if row != item:
            raise ValueError('Readonly source changed')
        rows.append(row)
    return rows


def main():
    control = ROOT / 'execution_v1'
    control.mkdir(exist_ok=False)
    before = source_pins()
    command = [sys.executable, '-I', '-B', str(ROOT / 'read_saved.py'),
               '--original-root', str(BASE / 'root_poisson_horizon_actual_v1'),
               '--frozen-source', str(BASE / 'runtime_hia_absorbing_poisson_finite_horizon_v1'),
               '--output', str(ROOT / 'actual_readback_v1')]
    request = {'schema': 'repo-audit.saved-readonly.local-request.v1', 'argv': command,
               'cwd': str(ROOT), 'timeout_seconds': 55, 'child_cpu_soft_hard_seconds': [50, 55],
               'child_address_space_bytes': 1 << 30,
               'scope': 'saved original bytes/types/references/comparisons only',
               'new_candidate_or_scientific_calls': 0}
    create(control / 'REQUEST.json', raw_json(request))
    create(control / 'SOURCE_BEFORE.json', raw_json(before))
    started = time.monotonic()
    failure = None
    stdout = stderr = b''
    returncode = None
    try:
        p = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=55, check=False)
        stdout, stderr, returncode = p.stdout, p.stderr, p.returncode
    except BaseException as error:
        stdout = getattr(error, 'stdout', None) or b''
        stderr = getattr(error, 'stderr', None) or b''
        failure = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
    create(control / 'stdout.original', stdout)
    create(control / 'stderr.original', stderr)
    after = source_pins()
    create(control / 'SOURCE_AFTER.json', raw_json(after))
    outcome = {'returncode': returncode, 'failure': failure, 'timed_out': failure is not None and failure['type'] == 'TimeoutExpired',
               'wall_seconds_hex': (time.monotonic() - started).hex(),
               'source_before_equals_after': before == after,
               'stdout': {'bytes': len(stdout), 'sha256': hashlib.sha256(stdout).hexdigest()},
               'stderr': {'bytes': len(stderr), 'sha256': hashlib.sha256(stderr).hexdigest()},
               'new_scientific_calls': 0}
    create(control / 'PROCESS.json', raw_json(outcome))
    print(json.dumps(outcome, sort_keys=True))
    return 0 if returncode == 0 and failure is None and not stderr and before == after else 1


if __name__ == '__main__':
    raise SystemExit(main())
