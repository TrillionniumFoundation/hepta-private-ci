"""External waited accounting for the already reviewed cooperative owner."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


root = Path(sys.argv[1])
request_sha = sys.argv[2]
request_path = root / 'OWNER_REQUEST.private.json'
raw = request_path.read_bytes()
if hashlib.sha256(raw).hexdigest() != request_sha:
    raise ValueError('request identity')
request = json.loads(raw)
source = Path(request['source_root'])
before = time.monotonic()
with (root / 'EXTERNAL_STDOUT.log').open('xb') as stdout, (root / 'EXTERNAL_STDERR.log').open('xb') as stderr:
    child = subprocess.Popen([sys.executable, '-B', str(source / 'owned_process.py'),
        str(request_path), request_sha], stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
    pid, status, usage = os.wait4(child.pid, 0)
    if pid != child.pid:
        raise RuntimeError('exact owner wait identity')
    code = os.waitstatus_to_exitcode(status)
    child.returncode = code
    stdout.flush(); os.fsync(stdout.fileno())
    stderr.flush(); os.fsync(stderr.fileno())
record = dict(schema='hepta-webench-external-owner-wait-v1', request_sha256=request_sha,
    owner_reaped=True, owner_exit_code=code, waited_cpu_seconds=usage.ru_utime + usage.ru_stime,
    wall_seconds=time.monotonic() - before,
    cost_scope='Owner and its waited descendants through wait4; nested owner/science CPU must not be added again',
    unmeasured_tail='This receipt write and observer exit', automatic_retry=False)
body = (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()
with (root / 'EXTERNAL_RESULT.json').open('xb') as stream:
    stream.write(body); stream.flush(); os.fsync(stream.fileno())
print(json.dumps(record), flush=True)
raise SystemExit(code if code >= 0 else 1)
