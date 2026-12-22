#!/usr/bin/env python3
"""Create-only execution of the already frozen exact collocation analysis."""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open('x') as f:
        json.dump(value, f, indent=2)
        f.write('\n')


def main():
    if sys.argv[1:] != ['--run-frozen-once']:
        return 2
    if (ROOT / 'LAUNCH_STARTED.json').exists() or (ROOT / 'execution-v1').exists():
        raise RuntimeError('original attempt already exists')
    freeze = json.loads((ROOT / 'FREEZE.json').read_bytes())
    for entry in freeze['files']:
        p = ROOT / entry['path']
        if p.is_symlink() or not p.is_file() or p.stat().st_size != entry['bytes'] or digest(p) != entry['sha256']:
            raise RuntimeError('frozen input or program changed: ' + entry['path'])
    fs = os.statvfs(ROOT)
    available = fs.f_bavail * fs.f_frsize
    if available < 128 * 1024**2:
        raise RuntimeError('less than 128 MiB available')
    command = [sys.executable, str(ROOT / 'exact_collocation_v1.py'), '--run-frozen-once']
    write(ROOT / 'LAUNCH_STARTED.json', {'command': command, 'freeze_sha256': digest(ROOT / 'FREEZE.json'),
          'unix_ns': time.time_ns(), 'pid': os.getpid(), 'retries': 0, 'available_bytes': available})
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    begun = time.perf_counter()
    timed_out = False
    with (ROOT / 'STDOUT.txt').open('xb') as out, (ROOT / 'STDERR.txt').open('xb') as err:
        try:
            completed = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out,
                                       stderr=err, timeout=265, check=False)
            code = completed.returncode
        except subprocess.TimeoutExpired:
            timed_out, code = True, None
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {'exit_code': code, 'timed_out': timed_out, 'wall_seconds': time.perf_counter() - begun,
              'child_user_seconds': after.ru_utime - before.ru_utime,
              'child_system_seconds': after.ru_stime - before.ru_stime,
              'stdout_sha256': digest(ROOT / 'STDOUT.txt'), 'stderr_sha256': digest(ROOT / 'STDERR.txt'),
              'retries': 0,
              'final_execution_bytes': sum(p.stat().st_size for p in (ROOT / 'execution-v1').rglob('*') if p.is_file()),
              'stdout_bytes': (ROOT / 'STDOUT.txt').stat().st_size,
              'stderr_bytes': (ROOT / 'STDERR.txt').stat().st_size,
              'timeout_scope': '265 seconds for subprocess; 240-second inner analysis alarm excludes import/preflight/final serialization',
              'output_budget_scope': '16 MiB per-file OS limit; 32 MiB checked after each Cell, not a hard total cap'}
    write(ROOT / 'LAUNCH_RESULT.json', result)
    print(json.dumps(result))
    return 124 if timed_out else code


if __name__ == '__main__':
    sys.exit(main())
