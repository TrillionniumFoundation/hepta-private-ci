"""Freeze a source-only Kaggle qualification without modifying scientific code."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--study', type=Path, required=True, help='Directory with the four reviewed scientific files')
parser.add_argument('--backend', type=Path, required=True, help='Directory with the seven pinned original backend files')
parser.add_argument('--output', type=Path, required=True, help='New package directory; must not exist')
parser.add_argument('--request-id', required=True, help='New registered runtime request identity')
args = parser.parse_args()
STUDY, BACKEND, OUTPUT = args.study, args.backend, args.output
OUTPUT.mkdir(parents=True, exist_ok=False)
files = {name: (STUDY / name).read_bytes() for name in
         ('run.py', 'backend.py', 'law_consistent_sampler.py', 'BACKEND_SOURCES.json')}
for name, expected in json.loads(files['BACKEND_SOURCES.json'])['files'].items():
    data = (BACKEND / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected, name
    files['frozen_backend/' + name] = data
manifest = {'schema': 'hepta.ndu.f5db.source-only-qualification-manifest.v1',
            'scientific_source_unmodified': True,
            'private_checkpoints': 0,
            'files': {name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                      for name, data in sorted(files.items())}}
manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode()
files['SOURCE_MANIFEST.json'] = manifest_bytes
buffer = io.BytesIO()
with tarfile.open(fileobj=buffer, mode='w:xz', preset=6) as archive:
    for name, data in sorted(files.items()):
        member = tarfile.TarInfo(name)
        member.size = len(data)
        member.mode = 0o600
        member.mtime = 0
        archive.addfile(member, io.BytesIO(data))
payload = buffer.getvalue()
payload_sha = hashlib.sha256(payload).hexdigest()
manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()
(OUTPUT / 'SOURCE_MANIFEST.json').write_bytes(manifest_bytes)
(OUTPUT / 'FROZEN_SOURCE.tar.xz').write_bytes(payload)
prefix = """\"\"\"Run the immutable zero-update Hepta common-primal qualification once.\"\"\"
import base64, hashlib, io, json, os, pathlib, platform, subprocess, sys, tarfile, time
ROOT = pathlib.Path.cwd()
SOURCE = ROOT / 'f5db-source'
RESULT = ROOT / 'f5db-result'
SOURCE.mkdir(exist_ok=False)
RESULT.mkdir(exist_ok=False)
"""
prefix += 'PAYLOAD = base64.b85decode(' + repr(base64.b85encode(payload).decode()) + ')\n'
prefix += 'PAYLOAD_SHA = ' + repr(payload_sha) + '\n'
prefix += 'MANIFEST_SHA = ' + repr(manifest_sha) + '\n'
body = """assert hashlib.sha256(PAYLOAD).hexdigest() == PAYLOAD_SHA
with tarfile.open(fileobj=io.BytesIO(PAYLOAD), mode='r:xz') as archive:
    seen = set()
    for member in archive.getmembers():
        parts = pathlib.PurePosixPath(member.name)
        assert member.isfile() and not parts.is_absolute() and '..' not in parts.parts and member.name not in seen
        seen.add(member.name)
        path = SOURCE / member.name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(archive.extractfile(member).read())
manifest_raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
assert hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA
manifest = json.loads(manifest_raw)
assert set(seen) == set(manifest['files']) | {'SOURCE_MANIFEST.json'}
for name, identity in manifest['files'].items():
    data = (SOURCE / name).read_bytes()
    assert len(data) == identity['bytes'] and hashlib.sha256(data).hexdigest() == identity['sha256']
env = dict(os.environ)
env.update(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', CUDA_VISIBLE_DEVICES='', PYTHONDONTWRITEBYTECODE='1')
command = [sys.executable, '-B', str(SOURCE / 'run.py'), '--source', str(SOURCE / 'frozen_backend'), '--output', str(RESULT / 'RESULT.json')]
started = time.time()
with (RESULT / 'stdout.log').open('xb') as out, (RESULT / 'stderr.log').open('xb') as err:
    child = subprocess.run(command, cwd=SOURCE, env=env, stdout=out, stderr=err, check=False, timeout=600)
files = sorted(path for path in RESULT.rglob('*') if path.is_file())
receipt = {'schema': 'hepta.ndu.f5db.common-primal-cloud-execution.v1',
           'source_manifest_sha256': MANIFEST_SHA, 'payload_sha256': PAYLOAD_SHA,
           'python': platform.python_version(), 'platform': platform.platform(),
           'source_only': True, 'private_checkpoints': 0, 'optimizer_updates_requested': 0,
           'exit_code': child.returncode, 'elapsed_seconds': time.time() - started,
           'scientific_complete': child.returncode == 0 and (RESULT / 'RESULT.json').is_file(),
           'original_result_and_failure_prefix_retained': True,
           'files': {path.relative_to(RESULT).as_posix(): {'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()} for path in files}}
with tarfile.open(ROOT / 'RAW_OUTPUT.tar.xz', 'w:xz', preset=6) as archive:
    for path in files:
        archive.add(path, arcname=path.relative_to(RESULT).as_posix(), recursive=False)
raw = (ROOT / 'RAW_OUTPUT.tar.xz').read_bytes()
receipt['raw_archive'] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
(ROOT / 'CLOUD_EXECUTION.json').write_text(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False) + '\\n')
print(json.dumps(receipt, sort_keys=True))
if child.returncode:
    raise SystemExit(child.returncode)
"""
entry = (prefix + body).encode()
(OUTPUT / 'ENTRY.py').write_bytes(entry)
package = {'schema': 'hepta.ndu.f5db.cloud-package.v1', 'entry_sha256': hashlib.sha256(entry).hexdigest(),
           'entry_bytes': len(entry), 'source_manifest_sha256': manifest_sha,
           'source_payload_sha256': payload_sha, 'source_payload_bytes': len(payload),
           'request_id': args.request_id,
           'declared_artifacts': ['CLOUD_EXECUTION.json', 'RAW_OUTPUT.tar.xz'],
           'source_files': len(files), 'optimizer_updates_requested': 0}
(OUTPUT / 'PACKAGE.json').write_text(json.dumps(package, indent=2, sort_keys=True) + '\n')
print(json.dumps(package, indent=2, sort_keys=True))
