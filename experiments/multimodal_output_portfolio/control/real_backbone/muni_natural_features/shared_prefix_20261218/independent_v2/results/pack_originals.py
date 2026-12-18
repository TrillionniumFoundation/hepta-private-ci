"""Archive exact retained artifacts; no model or scientific source is executed."""
import hashlib
import json
from pathlib import Path
import stat
import zipfile

BASE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2')
JOB = Path('/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a28849b2e8-774e-4bbb')
MANIFEST_SHA = 'da9d3d0d6f0d4ae6015f2383d59aa916daafb644f9d53c95d9659ccec09a6165'


def read(path, expected):
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size < 1048576
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected
    return data


manifest_bytes = read(BASE / 'results/artifact-manifest.json', MANIFEST_SHA)
manifest = json.loads(manifest_bytes)
assert manifest['complete'] is True and len(manifest['files']) == 42
names = [row['path'] for row in manifest['files']]
assert len(set(names)) == 42 and all(Path(name).name == name for name in names)
assert {p.name for p in (BASE / 'results').iterdir()} == set(names) | {'artifact-manifest.json'}
payloads = {'results/artifact-manifest.json': manifest_bytes}
for row in manifest['files']:
    payload = read(BASE / 'results' / row['path'], row['sha256'])
    assert len(payload) == row['bytes']
    payloads['results/' + row['path']] = payload
for name, path, sha in [
    ('SOURCE_BINDING.json', BASE / 'SOURCE_BINDING.json', 'a861b737e4a24938431a5e812b2772522992e1d501a1498dacec6bbaaea59c6d'),
    ('sources/PROTOCOL.json', BASE / 'sources/PROTOCOL.json', 'c62ac9f4e46eb42f0e1392e3444fcaecb894e21341c26f2e0451b89d24f07b8f'),
    ('sources/prefix_cursor.py', BASE / 'sources/prefix_cursor.py', 'd1b98d64182282677dae2947850796d03cdca6caa84dc597715ff9c52f7d0288'),
    ('sources/run_prefix.py', BASE / 'sources/run_prefix.py', '4c3324ab576bc98c73085a2621efd4d63e53b2c571a6294cb285b9a8bf061273'),
    ('runtime/stdout.log', JOB / 'stdout.log', 'bfef9185c3b3090e6b134a9300980294600889d2addcc7cd43a9976dafdcf969'),
    ('runtime/exit.json', JOB / 'exit.json', '0f15d5f5e3f62cd18e2c4983cc5ea9999c90d969ed3dad59b3ae2966f83395f9'),
]:
    payloads[name] = read(path, sha)
assert sum(map(len, payloads.values())) < 3145728
destination = BASE / 'ORIGINAL_RESULTS.zip'
with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name, payload in sorted(payloads.items()):
        archive.writestr(name, payload)
with zipfile.ZipFile(destination) as archive:
    assert archive.testzip() is None and set(archive.namelist()) == set(payloads)
    assert all(archive.read(name) == payload for name, payload in payloads.items())
data = destination.read_bytes()
assert len(data) < 2097152
print(json.dumps({'path': str(destination), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                  'members': len(payloads), 'original_result_files': 42,
                  'source_manifest_sha256': MANIFEST_SHA, 'new_scientific_execution': False}, sort_keys=True))
