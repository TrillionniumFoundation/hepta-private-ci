"""Read-only closed-source/receipt and absent-output observation before science H start."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

root = Path('/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-v1')
transport = Path('/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-transport-v1')
assert __debug__ and len(sys.argv) == 4 and root.resolve(strict=True) == root
freeze_sha, publication, receipt_sha = sys.argv[1:]
frozen, actual = root / 'frozen_v1', {}
assert frozen.resolve(strict=True) == frozen
for path in sorted(frozen.rglob('*')):
    assert not path.is_symlink() and (path.is_file() or path.is_dir())
    if path.is_file():
        before = path.stat()
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        raw = path.read_bytes()
        after = path.stat()
        assert all(getattr(before, k) == getattr(after, k) for k in ('st_dev', 'st_ino', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
        actual[str(path.relative_to(frozen))] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
assert len(actual) == 42 and actual['SOURCE_FREEZE.json']['sha256'] == freeze_sha
freeze = json.loads((frozen / 'SOURCE_FREEZE.json').read_bytes())
assert freeze['schema'] == 'hepta.rowwise-qplus-bridge.freeze.v1'
assert freeze['locations']['frozen_root'] == str(frozen) and actual == freeze['files'] | {'SOURCE_FREEZE.json': actual['SOURCE_FREEZE.json']}
raw = (transport / 'PUBLICATION_RECEIPT.json').read_bytes()
assert hashlib.sha256(raw).hexdigest() == receipt_sha
receipt = json.loads(raw)
assert receipt['schema'] == 'hepta.rowwise-qplus-bridge.publication.v1' and receipt['commit'] == publication
assert receipt['source_freeze_sha256'] == freeze_sha and receipt['files'] == actual and receipt['all_content_and_blob_equal'] is True
assert receipt['actual_ref']['exit_code'] == 0 and receipt['actual_ref']['observed_commit'] == publication
absent = ['outer_cache_v1', 'child_cache_v1', 'run_v1']
for name in absent:
    path = root / name
    assert not path.exists() and not path.is_symlink(), name
disk = os.statvfs(root)
assert disk.f_bavail * disk.f_frsize >= 2147483648
print(json.dumps({'passed': True, 'observed_unix_ns': time.time_ns(), 'source_members': len(actual),
                  'freeze_sha256': freeze_sha, 'publication': publication, 'receipt_sha256': receipt_sha,
                  'absent': absent, 'free_bytes': disk.f_bavail * disk.f_frsize, 'scientific_imports': 0}, sort_keys=True), flush=True)
