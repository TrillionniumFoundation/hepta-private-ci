#!/usr/bin/env python3
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p, obj):
    with p.open('x') as f:
        json.dump(obj, f, indent=2)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def main():
    if (ROOT / 'LAUNCH_STARTED.json').exists() or (ROOT / 'execution-v1').exists():
        raise RuntimeError('verification event already attempted')
    freeze = json.loads((ROOT / 'FREEZE.json').read_bytes())
    for e in freeze['files']:
        p = ROOT / e['path']
        if not p.is_file() or p.is_symlink() or p.stat().st_size != e['bytes'] or digest(p) != e['sha256']:
            raise ValueError('verification code changed')
    command = [sys.executable, str(ROOT / 'verify_saved_witness.py'), '--verify-once']
    write(ROOT / 'LAUNCH_STARTED.json', {'command': command, 'freeze_sha256': digest(ROOT / 'FREEZE.json'), 'unix_ns': time.time_ns(), 'pid': os.getpid()})
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    timed_out = False
    with (ROOT / 'STDOUT.txt').open('xb') as out, (ROOT / 'STDERR.txt').open('xb') as err:
        try:
            done = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=out, stderr=err, timeout=120, check=False)
            code = done.returncode
        except subprocess.TimeoutExpired:
            code, timed_out = None, True
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {'exit_code': code, 'timed_out': timed_out, 'wall_seconds': time.perf_counter() - started,
              'child_user_seconds': after.ru_utime - before.ru_utime, 'child_system_seconds': after.ru_stime - before.ru_stime,
              'stdout_sha256': digest(ROOT / 'STDOUT.txt'), 'stderr_sha256': digest(ROOT / 'STDERR.txt'),
              'final_execution_bytes': sum(p.stat().st_size for p in (ROOT / 'execution-v1').rglob('*') if p.is_file()),
              'retries': 0}
    write(ROOT / 'LAUNCH_RESULT.json', result)
    print(json.dumps(result))
    return 124 if timed_out else code


if __name__ == '__main__':
    sys.exit(main())
