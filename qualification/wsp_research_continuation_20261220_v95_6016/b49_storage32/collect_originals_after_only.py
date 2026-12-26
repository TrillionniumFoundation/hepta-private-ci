"""Preserve existing producer output bytes once; no producer or model imports."""
import resource
import signal
resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(20)
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import zipfile

ROOT = Path('/home/qian-qi/.local/share/hepta-research/wsp601614-b49-storage32-producer-v95-v1')
SOURCE = ROOT / 'actual_producer_v2'
ARCHIVE = ROOT / 'complete_output_originals_v1.private.zip'
START, CPU = time.monotonic(), time.process_time()
NAMES = {'INTENT.json', 'RESULT.json', 'STORAGE_PREFLIGHT.json',
         'NUMERIC_PROFILE_BEFORE.json', 'NUMERIC_PROFILE_AFTER.json'}
NAMES.update(role + suffix for role in ('parent', 'naive', 'robust')
             for suffix in ('_Q6.f64le', '_ACTIONS.u8', '_ROWS.private.json'))
assert {p.name for p in SOURCE.iterdir()} == NAMES and len(NAMES) == 14
DATA = {}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def stamp(s):
    return tuple(getattr(s, k) for k in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink'))


for name in sorted(NAMES):
    path = SOURCE / name
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and 0 <= s.st_size <= 4 << 20
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        assert stamp(os.fstat(stream.fileno())) == stamp(s)
        raw = stream.read(s.st_size + 1)
        assert stamp(os.fstat(stream.fileno())) == stamp(s)
    assert stamp(path.lstat()) == stamp(s) and len(raw) == s.st_size
    DATA[name] = raw
assert sum(map(len, DATA.values())) <= 8 << 20
assert pin(DATA['RESULT.json']) == {'bytes': 4806, 'sha256': '908d2d98814c8dc353140ade1e87e9fa67612d331ca08d62ef6425b502b5b3a7'}
result = json.loads(DATA['RESULT.json'])
assert result['completed'] is True and result['accepted'] is True
for role in ('parent', 'naive', 'robust'):
    for ref in result['refs'][role].values():
        assert pin(DATA[ref['name']]) == {'bytes': ref['bytes'], 'sha256': ref['sha256']}
assert DATA['NUMERIC_PROFILE_BEFORE.json'] == DATA['NUMERIC_PROFILE_AFTER.json']
manifest = {'schema': 'root-b49-storage32-complete-original-output-v1',
            'files': {n: pin(v) for n, v in DATA.items()},
            'original_file_count': 14, 'original_total_bytes': sum(map(len, DATA.values())),
            'new_producer_model_optimizer_PMF_world_calls': 0}
manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
os.umask(0o077)
with ARCHIVE.open('xb') as target:
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, raw in sorted(DATA.items()):
            archive.writestr(name, raw)
        archive.writestr('ORIGINAL_OUTPUT_MANIFEST.json', manifest_raw)
    target.flush()
    os.fsync(target.fileno())
with zipfile.ZipFile(ARCHIVE) as archive:
    assert archive.testzip() is None and len(archive.infolist()) == 15
    for name, raw in DATA.items():
        assert archive.read(name) == raw and (SOURCE / name).read_bytes() == raw
    assert archive.read('ORIGINAL_OUTPUT_MANIFEST.json') == manifest_raw
raw_archive = ARCHIVE.read_bytes()
assert len(raw_archive) <= 4 << 20
print(json.dumps({'completed': True, 'after_only': True, 'archive': {'path': str(ARCHIVE), **pin(raw_archive)},
                  'manifest': manifest, 'CPU_seconds': time.process_time()-CPU,
                  'wall_seconds': time.monotonic()-START}, sort_keys=True), flush=True)
