#!/usr/bin/env python3
"""Single, separately receipted recovery attempt; no scientific code changes."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write('\n')


def main():
    if sys.argv[1:] != ['--run-frozen-once']:
        print('Prepared only; pass --run-frozen-once after independent review.')
        return 2
    assert not (ROOT/'LAUNCH_STARTED.json').exists()
    assert not (ROOT/'execution-v2').exists()
    freeze = json.loads((ROOT/'FREEZE.json').read_bytes())
    for item in freeze['files'] + freeze['inputs']:
        p = Path(item['path']) if item.get('absolute') else ROOT/item['path']
        assert p.is_file() and not p.is_symlink()
        assert p.stat().st_size == item['bytes'] and digest(p) == item['sha256'], str(p)
    space = os.statvfs(ROOT)
    available = space.f_bavail * space.f_frsize
    assert available >= 512 * 1024**2, ('insufficient output space', available)
    argv = [sys.executable, str(ROOT/'analyze_population_v2.py'), '--run-frozen-once']
    write_new(ROOT/'LAUNCH_STARTED.json', dict(
        experiment_id=freeze['experiment_id'], command=argv,
        freeze_sha256=digest(ROOT/'FREEZE.json'), available_bytes=available,
        unix_ns=time.time_ns(), pid=os.getpid(), retries=0))
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.perf_counter()
    timeout = False
    with (ROOT/'STDOUT.txt').open('xb') as stdout, (ROOT/'STDERR.txt').open('xb') as stderr:
        try:
            completed = subprocess.run(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                       stdout=stdout, stderr=stderr, timeout=145, check=False)
            exit_code = completed.returncode
        except subprocess.TimeoutExpired:
            timeout = True
            exit_code = None
    elapsed = time.perf_counter() - started
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = dict(experiment_id=freeze['experiment_id'], exit_code=exit_code,
        timed_out=timeout, wall_seconds=elapsed,
        child_user_seconds=after.ru_utime-before.ru_utime,
        child_system_seconds=after.ru_stime-before.ru_stime,
        stdout_sha256=digest(ROOT/'STDOUT.txt'), stderr_sha256=digest(ROOT/'STDERR.txt'),
        prior_attempt_exit_code=1, prior_attempt_cost_complete=False,
        repeated_scope='All eight candidates; prior six complete and partial seventh preserved.',
        retries=0)
    write_new(ROOT/'LAUNCH_RESULT.json', receipt)
    print(json.dumps(receipt))
    return 124 if timeout else exit_code


if __name__ == '__main__':
    sys.exit(main())
