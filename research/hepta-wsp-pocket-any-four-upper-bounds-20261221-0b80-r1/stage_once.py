"""Byte-only, one-time staging of the approved any-four event; no neuron math."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import zipfile

resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 ** 2,) * 2)
resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024 ** 2,) * 2)
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
signal.alarm(45)
started = time.monotonic()
payload = json.loads(sys.stdin.buffer.read(1024 ** 2 + 1))
raw_archive = base64.b64decode(payload['archive_b64'], validate=True)
frozen = base64.b64decode(payload['frozen_b64'], validate=True)
assert len(raw_archive) == 305041
assert hashlib.sha256(raw_archive).hexdigest() == '000182d6c80a90d9a794450c7accc3f7a691355e2ece76a54cb81bec672606ce'
assert hashlib.sha256(frozen).hexdigest() == 'f5bc94844339ebba09cd1209f1693d56da2020fc5fe231a5e3745406bcf8f061'
root = Path('/tmp/wsp0b80-pocket-any-four-upper-bound-v1')
original = Path('/tmp/wsp0b80-pocket-joint-bound-preparation-v1/inputs/INPUT_MANIFEST.json')
assert hashlib.sha256(original.read_bytes()).hexdigest() == '6ce8c365abe294f6fb2593299d01d14c743030e423eb08f293165ba7f03ba755'
assert os.nice(0) >= 15
root.mkdir(mode=0o700, exist_ok=False)
records = []

def put(name, raw):
    relative = Path(name)
    assert not relative.is_absolute() and '..' not in relative.parts
    target = root / relative
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with target.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert target.read_bytes() == raw
    records.append({'path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})

with zipfile.ZipFile(io.BytesIO(raw_archive)) as archive:
    manifest_raw = archive.read('REVIEW_PACKAGE_MANIFEST.json')
    assert hashlib.sha256(manifest_raw).hexdigest() == 'c1309f90c3773353a4f893f27c411750570a1aa2566c7ed0d4cd21818bae5df9'
    manifest = json.loads(manifest_raw)
    assert manifest['file_count'] == 14
    names = [item['path'] for item in manifest['files']] + ['REVIEW_PACKAGE_MANIFEST.json']
    assert len(archive.namelist()) == len(set(archive.namelist())) == 15
    assert sorted(archive.namelist()) == sorted(names)
    assert sum(item['bytes'] for item in manifest['files']) == manifest['bytes'] == 1528834
    for item in manifest['files']:
        raw = archive.read(item['path'])
        assert len(raw) == item['bytes'] and hashlib.sha256(raw).hexdigest() == item['sha256']
        put(item['path'], raw)
    put('REVIEW_PACKAGE_MANIFEST.json', manifest_raw)
    draft = json.loads(archive.read('PROTOCOL_DRAFT.json'))
    approved = json.loads(frozen)
    assert [key for key in draft if draft[key] != approved[key]] == ['status']
    assert set(draft) == set(approved) and approved['status'] == 'FROZEN_APPROVED_ONCE'
put('PROTOCOL_FROZEN.json', frozen)
put('REVIEW_PACKAGE.private.zip', raw_archive)
receipt = {'status': 'BYTE_STAGING_COMPLETE_NO_SCIENCE_EXECUTION', 'root': str(root),
           'records': records, 'wall_seconds': time.monotonic() - started,
           'new_neuron_evaluations': 0, 'new_model_runtime_calls': 0, 'new_optimizers': 0}
put('STAGING_RECEIPT.json', (json.dumps(receipt, sort_keys=True, separators=(',', ':')) + '\n').encode())
print(json.dumps({'status': receipt['status'], 'root': str(root), 'files': len(records),
                  'wall_seconds': time.monotonic() - started, 'new_science_execution': 0}), flush=True)
signal.alarm(0)
