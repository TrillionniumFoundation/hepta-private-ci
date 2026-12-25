"""Copy approved source/protocol bytes only; no numeric input evaluation."""
from pathlib import Path
import base64
import hashlib
import json
import os
import resource
import sys
import time

start, cpu = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 ** 2,) * 2)
resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024 ** 2,) * 2)
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
p = json.load(sys.stdin)
root = Path('/tmp/wsp0b80-pocket-saved-budget-necessity-v1')
assert p['root'] == str(root)
assert [x['path'] for x in p['files']] == ['budget_bounds_from_saved.py', 'PROTOCOL_FROZEN.json']
root.mkdir(mode=0o700, exist_ok=False)
records = []
for item in p['files']:
    raw = base64.b64decode(item['base64'], validate=True)
    assert len(raw) == item['bytes'] < 64 * 1024
    assert hashlib.sha256(raw).hexdigest() == item['sha256']
    with (root / item['path']).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert (root / item['path']).read_bytes() == raw
    records.append({k: item[k] for k in ('path', 'bytes', 'sha256')})
receipt = {'status': 'BYTE_STAGE_COMPLETE', 'files': records,
           'numeric_input_decodes': 0, 'model_or_fit_calls': 0,
           'cpu_seconds_before_receipt': time.process_time() - cpu,
           'wall_seconds_before_receipt': time.monotonic() - start}
raw = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()
with (root / 'STAGING_RECEIPT.json').open('xb') as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
print(raw.decode(), end='', flush=True)
