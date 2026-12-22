#!/usr/bin/env python3
"""Create-only launch and independent costs for the frozen block diagnostic."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path,obj):
    with path.open('x') as f:json.dump(obj,f,indent=2,allow_nan=False);f.write('\n')


def main():
    if sys.argv[1:]!=['--run-frozen-once']:
        print('Prepared only; use --run-frozen-once after independent source review.')
        return 2
    if (ROOT/'LAUNCH_STARTED.json').exists() or (ROOT/'execution-v1').exists():
        raise RuntimeError('create-only attempt already exists')
    freeze=json.loads((ROOT/'FREEZE.json').read_bytes())
    for item in freeze['files']+freeze['inputs']:
        p=Path(item['path']) if item.get('absolute') else ROOT/item['path']
        if not p.is_file() or p.is_symlink() or p.stat().st_size!=item['bytes'] or digest(p)!=item['sha256']:
            raise RuntimeError('input/source mismatch: '+str(p))
    disk=os.statvfs(ROOT);available=disk.f_bavail*disk.f_frsize
    if available<512*1024**2:raise RuntimeError('less than 512 MiB available')
    command=[sys.executable,str(ROOT/'block_diagnostics_v1.py'),'--run-frozen-once']
    write_new(ROOT/'LAUNCH_STARTED.json',dict(experiment_id=freeze['experiment_id'],command=command,
        freeze_sha256=digest(ROOT/'FREEZE.json'),unix_ns=time.time_ns(),pid=os.getpid(),
        available_bytes=available,retries=0,core_wall_budget_seconds=240,collector_timeout_seconds=265))
    before=resource.getrusage(resource.RUSAGE_CHILDREN);started=time.perf_counter();timeout=False
    with (ROOT/'STDOUT.txt').open('xb') as stdout,(ROOT/'STDERR.txt').open('xb') as stderr:
        try:
            result=subprocess.run(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,timeout=265,check=False)
            exit_code=result.returncode
        except subprocess.TimeoutExpired:
            timeout=True;exit_code=None
    elapsed=time.perf_counter()-started;after=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt=dict(experiment_id=freeze['experiment_id'],exit_code=exit_code,timed_out=timeout,
        wall_seconds=elapsed,child_user_seconds=after.ru_utime-before.ru_utime,
        child_system_seconds=after.ru_stime-before.ru_stime,stdout_sha256=digest(ROOT/'STDOUT.txt'),
        stderr_sha256=digest(ROOT/'STDERR.txt'),retries=0,
        scope='One frozen saved-record analytical diagnostic; no native model or training calls.')
    write_new(ROOT/'LAUNCH_RESULT.json',receipt);print(json.dumps(receipt))
    return 124 if timeout else exit_code


if __name__=='__main__':
    sys.exit(main())
