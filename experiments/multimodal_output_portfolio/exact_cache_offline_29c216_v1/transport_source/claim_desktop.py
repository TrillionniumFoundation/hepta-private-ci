"""Claim a new task-owned desktop transfer namespace without network access."""
import json
import os
from pathlib import Path
import signal

root = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-exact-wheel-cache-29c21622-v3')
os.umask(0o077)
signal.alarm(30)
assert not root.exists() and root.parent.resolve(strict=True) == root.parent
root.mkdir(mode=0o700)
for name in ('segments', 'service_originals', 'transfer_originals', 'incoming'):
    (root / name).mkdir(mode=0o700)
for i in range(75):
    name = 'segment_%04d' % i
    for parent in ('segments', 'service_originals'):
        (root / parent / name).mkdir(mode=0o700)
result = {'schema': 'ndu.asset-transfer-directory-claim.v1', 'passed': True,
    'root': str(root), 'segments': 75,
    'source_host': 'ai395', 'receiver_host': 'desktop',
    'transport_host': 'mac', 'source_alias': 'ai395-lan', 'receiver_alias': 'desktop-ts',
    'network_calls': 0, 'candidate_calls': 0, 'old_outputs_modified': False}
raw = (json.dumps(result, sort_keys=True) + '\n').encode()
with (root / 'TRANSFER_LAYOUT.original.json').open('xb') as f:
    f.write(raw)
    f.flush()
    os.fsync(f.fileno())
for p in (root, root.parent):
    fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
assert (root / 'TRANSFER_LAYOUT.original.json').read_bytes() == raw
print(raw.decode(), end='', flush=True)
