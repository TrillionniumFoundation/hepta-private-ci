"""Install the 39 root-finalized TRIAL metadata files without running science."""
import base64
import hashlib
import json
import os
import pathlib
import stat
import sys

BASE = pathlib.Path('/home/qian-qi/HeptaRuntimeTasks')
ARMS = {
    'equal': BASE / 'ndu-shared-projection-endpoint-29c21622-v1r4',
    'jpriority': BASE / 'ndu-shared-projection-jpriority-29c21622-v1r2',
    'ndu_only': BASE / 'ndu-shared-projection-ndu-only-29c21622-v1r1',
}
NAMES = (
    'READER_REQUEST', 'READER_START', 'READER_STATUS', 'READER_LOGS',
    'READER_RESULT', 'READER_RECEIPT', 'PROJECT_READER_INPUT',
    'PROJECT_REQUEST', 'PROJECT_START', 'PROJECT_STATUS', 'PROJECT_LOGS',
)
ALLOWED = {
    str(root / 'trial_input_metadata_v1' / (name + '.original.json'))
    for root in ARMS.values() for name in NAMES
} | {
    str(root / name) for root in ARMS.values()
    for name in ('trial.ROOT_REVIEW.json', 'trial.BINDING.json')
}
OUTPUT = BASE / 'ndu-shared-W-trial-root-admission-29c21622-v1r1' / 'TRIAL_INPUT_INSTALL_v1'

def checked_directory(path):
    if path.resolve(strict=True) != path or not path.is_dir():
        raise ValueError('Noncanonical directory: ' + str(path))

def read_regular(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
            raise ValueError('Not a bounded regular file: ' + str(path))
        return stream.read(65537)

def publish(path, body):
    checked_directory(path.parent)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    except FileExistsError:
        if read_regular(path) != body:
            raise ValueError('Existing bytes differ: ' + str(path))
        return 'existing_exact'
    with os.fdopen(fd, 'wb') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    if read_regular(path) != body:
        raise ValueError('Readback differs: ' + str(path))
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return 'created'

raw = sys.stdin.buffer.read(1048577)
if len(raw) > 1048576:
    raise ValueError('Metadata packet exceeds 1 MiB')
packet = json.loads(raw)
rows = packet['files']
if len(rows) != 39 or {row['destination'] for row in rows} != ALLOWED:
    raise ValueError('Expected the exact 39 finalized destinations')
prepared = []
for row in rows:
    body = base64.b64decode(row['data_base64'], validate=True)
    if len(body) != row['bytes'] or len(body) > 65536:
        raise ValueError('Metadata length mismatch')
    if hashlib.sha256(body).hexdigest() != row['sha256']:
        raise ValueError('Metadata digest mismatch')
    json.loads(body)
    prepared.append((row, body))
for root in ARMS.values():
    checked_directory(root)
    (root / 'trial_input_metadata_v1').mkdir(mode=0o755, exist_ok=True)
    checked_directory(root / 'trial_input_metadata_v1')
checked_directory(OUTPUT.parent)
OUTPUT.mkdir(mode=0o755, exist_ok=True)
checked_directory(OUTPUT)
installed = []
for row, body in prepared:
    disposition = publish(pathlib.Path(row['destination']), body)
    installed.append({k: row[k] for k in ('destination', 'bytes', 'sha256')})
    installed[-1]['disposition'] = disposition
receipt = {
    'schema': 'ndu.shared-W.trial-metadata-install.v1',
    'status': 'PASS', 'files': installed, 'file_count': len(installed),
    'packet_sha256': hashlib.sha256(raw).hexdigest(),
    'new_scientific_calls': 0, 'trial_dispatches': 0,
}
receipt_bytes = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()
receipt_path = OUTPUT / 'INSTALL_RESULT.json'
if receipt_path.exists():
    prior = json.loads(read_regular(receipt_path))
    if prior['packet_sha256'] != receipt['packet_sha256'] or prior['status'] != 'PASS':
        raise ValueError('Prior install receipt differs')
    receipt_bytes = read_regular(receipt_path)
else:
    publish(receipt_path, receipt_bytes)
print(json.dumps({'status': 'PASS', 'file_count': 39, 'receipt': str(receipt_path),
                  'bytes': len(receipt_bytes), 'sha256': hashlib.sha256(receipt_bytes).hexdigest(),
                  'new_scientific_calls': 0, 'trial_dispatches': 0}))
