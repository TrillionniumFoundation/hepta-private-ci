"""Read every declared result artifact once and create an isolated evidence archive."""
import hashlib
import io
import json
import os
import resource
import signal
import stat
import tarfile
import time
from pathlib import Path

START, CPU = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 ** 2, 256 * 1024 ** 2))
resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 ** 2, 16 * 1024 ** 2))
signal.alarm(45)
root = Path('/tmp/wsp601614-v91-target012-causal-20261220')
destination = Path('/tmp/wsp601614-v91-target012-causal-evidence-20261220.tar.gz')
expected_result = {'bytes': 6529, 'sha256': 'caa8c7fd9967b2917c0ebcc32aafcb65edb4b704e4dd4c9bdd9d80e6870d0f52'}

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def read(name, expected):
    rel = Path(name)
    assert not rel.is_absolute() and '..' not in rel.parts
    path = root / rel
    before = path.lstat()
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 4 * 1024 ** 2
    raw = path.read_bytes()
    after = path.lstat()
    assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
    assert pin(raw) == expected
    return raw

result_raw = read('RESULT.json', expected_result)
result = json.loads(result_raw)
assert result['completed'] and result['all_280_policy_difference_identities_exact']
files = dict(result['artifacts_before_result'], **{'RESULT.json': expected_result})
assert sum(p['bytes'] for p in files.values()) <= 16 * 1024 ** 2 and len(files) <= 220
os.umask(0o077)
with destination.open('xb') as output:
    with tarfile.open(fileobj=output, mode='w:gz', compresslevel=6) as archive:
        for name, identity in sorted(files.items()):
            raw = read(name, identity)
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(raw), 0o600, 0
            archive.addfile(info, io.BytesIO(raw))
        manifest = (json.dumps({'schema': 'causal-complete-original-output-collection-v1', 'files': files, 'model_calls': 0}, sort_keys=True) + '\n').encode()
        info = tarfile.TarInfo('COLLECTION_MANIFEST.json')
        info.size, info.mode, info.mtime = len(manifest), 0o600, 0
        archive.addfile(info, io.BytesIO(manifest))
    output.flush()
    os.fsync(output.fileno())
assert destination.stat().st_size <= 16 * 1024 ** 2
print(json.dumps({'completed': True, 'archive': str(destination), **pin(destination.read_bytes()),
    'original_files': len(files), 'original_bytes': sum(p['bytes'] for p in files.values()),
    'model_calls': 0, 'CPU_seconds': time.process_time()-CPU, 'wall_seconds': time.monotonic()-START}, sort_keys=True), flush=True)
