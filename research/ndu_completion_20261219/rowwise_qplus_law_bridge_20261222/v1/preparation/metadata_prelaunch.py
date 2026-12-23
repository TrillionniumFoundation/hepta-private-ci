"""Read-only check immediately before the separate metadata process is started."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

root = Path('/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-v1')
transport = Path('/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-transport-v1')
assert __debug__ and len(sys.argv) == 2 and root.resolve(strict=True) == root
raw = (transport / 'SOURCE_PLAN.json').read_bytes()
assert hashlib.sha256(raw).hexdigest() == sys.argv[1]
plan, actual = json.loads(raw), {}
assert plan['schema'] == 'hepta.rowwise-qplus-bridge.source-plan.v1'
frozen = root / 'frozen_v1'
assert plan['locations']['frozen_root'] == str(frozen) and frozen.resolve(strict=True) == frozen
for path in sorted(frozen.rglob('*')):
    assert not path.is_symlink() and (path.is_file() or path.is_dir())
    if path.is_file():
        before = path.stat()
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        raw = path.read_bytes()
        after = path.stat()
        assert all(getattr(before, k) == getattr(after, k) for k in ('st_dev', 'st_ino', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
        actual[str(path.relative_to(frozen))] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
assert actual == plan['files'] and len(actual) == 40
absent = ['metadata_cache_v1', 'metadata_v1', 'frozen_v1/SOURCE_FREEZE.json', 'frozen_v1/execution/RUNTIME_EXTRA.json']
for name in absent:
    path = root / name
    assert not path.exists() and not path.is_symlink(), name
disk = os.statvfs(root)
assert disk.f_bavail * disk.f_frsize >= 67108864
print(json.dumps({'passed': True, 'observed_unix_ns': time.time_ns(), 'source_members': len(actual),
                  'source_plan_sha256': sys.argv[1], 'absent': absent,
                  'free_bytes': disk.f_bavail * disk.f_frsize, 'scientific_imports': 0}, sort_keys=True), flush=True)
