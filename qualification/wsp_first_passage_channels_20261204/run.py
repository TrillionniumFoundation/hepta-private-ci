"""One-shot bounded supervisor; preserve failures and never overwrite outputs."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
raw = (root/'PLAN.json').read_bytes()
digest = hashlib.sha256(raw).hexdigest()
assert digest == sys.argv[1]
with (root/'LAUNCH.json').open('x') as out:
    json.dump({'plan_sha256': digest, 'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'python': sys.executable, 'pid': os.getpid()}, out, sort_keys=True, indent=2)
    out.write('\n')

def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2*1024*1024, 2*1024*1024))
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(10)

start = time.monotonic()
with (root/'stdout.log').open('xb') as stdout, (root/'stderr.log').open('xb') as stderr:
    try:
        result = subprocess.run([sys.executable, str(root/'certify.py'), str(root), digest],
                                stdout=stdout, stderr=stderr, preexec_fn=limits, timeout=150, check=False)
        status = {'returncode': result.returncode, 'timeout': False}
    except subprocess.TimeoutExpired:
        status = {'returncode': None, 'timeout': True}
status.update(plan_sha256=digest, wall_seconds=time.monotonic()-start,
              ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
for name in ('stdout.log', 'stderr.log'):
    data = (root/name).read_bytes()
    status[name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
with (root/'EXECUTION_RECEIPT.json').open('x') as out:
    json.dump(status, out, sort_keys=True, indent=2)
    out.write('\n')
print(json.dumps(status, sort_keys=True))
raise SystemExit(0 if status['returncode'] == 0 else 2)
