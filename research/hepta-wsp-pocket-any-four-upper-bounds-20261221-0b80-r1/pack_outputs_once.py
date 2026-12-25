"""Archive completed immutable any-four outputs; no model or bound evaluation."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import time
import zipfile

resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 ** 2,) * 2)
resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2,) * 2)
signal.alarm(45)
started = time.monotonic()
root = Path('/tmp/wsp0b80-pocket-any-four-upper-bound-v1')
dest = Path('/tmp/wsp0b80-pocket-any-four-delivery-v1')
dest.mkdir(mode=0o700, exist_ok=False)
raw_manifest = (root / 'output/OUTPUT_MANIFEST.json').read_bytes()
assert hashlib.sha256(raw_manifest).hexdigest() == '09b0f9386cd87dd3dd9aebcbd926c91541db4c36c165a13f58b329462cdd25b8'
records = json.loads(raw_manifest)
assert len(records) == 3
selected = {}
for record in records:
    path = root / 'output' / record['path']
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
    assert len(raw) == record['bytes'] and hashlib.sha256(raw).hexdigest() == record['sha256']
    selected['output/' + record['path']] = raw
assert json.loads(selected['output/RESULT.json'])['status'] == 'ANY_FOUR_FULL_IDEAL_UPPER_BOUNDS_COMPLETE'
selected['output/OUTPUT_MANIFEST.json'] = raw_manifest
for name, expected in [('any_four_upper_bound.py', 'fab31cef01a650964444958bacb7913cc21cab9c2ac4afd8e6a8de311006d81e'),
                       ('PROTOCOL_FROZEN.json', 'f5bc94844339ebba09cd1209f1693d56da2020fc5fe231a5e3745406bcf8f061')]:
    raw = (root / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected
    selected[name] = raw
selected['STAGING_RECEIPT.json'] = (root / 'STAGING_RECEIPT.json').read_bytes()
pack_manifest = {'schema': 'hepta-any-four-raw-output-recovery-v1',
                 'new_scientific_runs': 0,
                 'files': [{'path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                           for name, raw in sorted(selected.items())]}
selected['RECOVERY_MANIFEST.json'] = (json.dumps(pack_manifest, sort_keys=True, separators=(',', ':')) + '\n').encode()
archive_path = dest / 'ANY_FOUR_RAW_OUTPUTS.private.zip'
with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name, raw in sorted(selected.items()):
        info = zipfile.ZipInfo(name, date_time=(2026, 12, 21, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o600 << 16
        archive.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
with zipfile.ZipFile(archive_path) as archive:
    assert len(archive.namelist()) == len(selected)
    for name, raw in selected.items():
        assert archive.read(name) == raw
receipt = {'status': 'ARCHIVE_VERIFIED_NO_SCIENCE_RERUN', 'path': str(archive_path),
           'bytes': archive_path.stat().st_size, 'sha256': hashlib.sha256(archive_path.read_bytes()).hexdigest(),
           'members': len(selected), 'wall_seconds': time.monotonic() - started}
with (dest / 'RECOVERY_RECEIPT.json').open('x') as stream:
    json.dump(receipt, stream, sort_keys=True)
    stream.write('\n')
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps(receipt, sort_keys=True), flush=True)
signal.alarm(0)
