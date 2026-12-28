"""Recover the exact existing rejected B49 run; no numerical/model execution."""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import time
import zipfile

HERE = Path(__file__).resolve().parent
SRC = HERE / 'recovered_archive'
start, cpu = time.monotonic(), time.process_time()
info = json.loads((SRC / 'REMOTE_INFO.json').read_bytes())
rows = json.loads((SRC / 'CHUNK_RECEIPTS.json').read_bytes())
assert len(rows) == 36 and info['size'] == 2304519
dest = SRC / 'Hepta_B49_Shared_Head_Realization_Attempt_20261222_0b80.private.zip'
h = hashlib.sha256()
position = 0
with dest.open('xb') as out:
    for row in rows:
        assert row['offset'] == position and row['version'] == info['version']
        raw = base64.b64decode((SRC / ('chunk_%03d.b64' % row['chunk'])).read_bytes().strip(), validate=True)
        assert hashlib.sha256(raw).hexdigest() == row['chunk_sha256']
        assert len(raw) == row['next_offset'] - position
        out.write(raw)
        h.update(raw)
        position += len(raw)
    out.flush()
    os.fsync(out.fileno())
assert position == info['size'] and h.hexdigest() == info['sha256']
assert hashlib.sha256(dest.read_bytes()).hexdigest() == info['sha256']
with zipfile.ZipFile(dest) as z:
    entries = z.infolist()
    assert len(entries) == 221 and len({e.filename for e in entries}) == len(entries)
    assert sum(e.file_size for e in entries) <= 32 * 1024**2
    inventory = []
    for e in entries:
        name = PurePosixPath(e.filename)
        assert not name.is_absolute() and '..' not in name.parts and not e.is_dir()
        assert e.file_size <= 4 * 1024**2
        raw = z.read(e)
        inventory.append({'path': e.filename, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'CRC': e.CRC})
    manifest = json.loads(z.read('BUNDLE_MANIFEST.json'))
out = {'schema': 'root-existing-b49-archive-byte-recovery-v1',
       'archive': {'path': str(dest), 'bytes': position, 'sha256': h.hexdigest()},
       'chunks': 36, 'members': len(entries), 'unpacked_bytes': sum(e.file_size for e in entries),
       'all_member_CRC_verified': True, 'inventory': inventory,
       'numerical_payloads_decoded': 0, 'model_solver_or_new_candidate_calls': 0,
       'CPU_seconds_before_receipt': time.process_time() - cpu,
       'wall_seconds_before_receipt': time.monotonic() - start}
for name, value in [('BYTE_RECOVERY.json', out), ('BUNDLE_MANIFEST_ORIGINAL.json', manifest)]:
    with (SRC / name).open('x') as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write('\n')
print(json.dumps({k:v for k,v in out.items() if k != 'inventory'}, sort_keys=True))
print(json.dumps({'manifest_type':type(manifest).__name__, 'manifest_keys': list(manifest)[:20]}, sort_keys=True))
print(json.dumps([x for x in inventory if any(y in x['path'] for y in ('LINEAR_SYSTEM','SOLE_PROPOSAL','EXACT_INNER_ROWS','TEACHER_ACTION_FAILURE','SUPPORT_AXIS','CANDIDATE_BODY','PARENT_BODY','NUMERIC_PROFILE'))],sort_keys=True))
