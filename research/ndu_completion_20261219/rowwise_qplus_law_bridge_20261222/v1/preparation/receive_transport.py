"""Create-only receive exactly three pinned source-transport files from stdin."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

began = time.monotonic()
root = Path('/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-transport-v1')
assert root.parent.resolve(strict=True) == root.parent
assert not root.exists() and not root.is_symlink()
items = json.loads(sys.stdin.buffer.read())
assert len(items) == 3 and {x['name'] for x in items} == {'byte_stage.py', 'SOURCE_PLAN.json', 'SOURCE_CAPSULE.private.json'}
decoded = {}
for item in items:
    assert str(root / item['name']) == item['path']
    raw = base64.b64decode(item['data_base64'], validate=True)
    assert len(raw) == item['bytes'] <= 1048576 and hashlib.sha256(raw).hexdigest() == item['sha256']
    decoded[item['name']] = raw
disk = os.statvfs(root.parent)
assert disk.f_bavail * disk.f_frsize >= 16777216
root.mkdir(mode=0o700)
actual = {}
for name, raw in decoded.items():
    path = root / name
    with path.open('xb') as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())
    st, reread = path.lstat(), path.read_bytes()
    assert stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and reread == raw
    actual[name] = {'bytes': len(reread), 'sha256': hashlib.sha256(reread).hexdigest()}
print(json.dumps({'passed': True, 'ordinary_create_only_copy': True, 'scientific_imports': 0,
                  'files': actual, 'elapsed_seconds': time.monotonic() - began}, sort_keys=True), flush=True)
