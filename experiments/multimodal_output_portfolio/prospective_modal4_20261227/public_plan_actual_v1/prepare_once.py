"""One metadata preparation using the installed frozen N7 CPU source."""
from pathlib import Path
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
import traceback

ROOT = Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1')
SOURCE = ROOT / 'frozen_source'
OUT = ROOT / 'public_plan_preparation_v1'
INPUT_SHA = '7cda646084734f925b0ac944f7911d8c81e68ed980cd206398d3607454c2e3e9'
SOURCE_SHA = 'd7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a'
ENTRY_SHA = '68b8c8296188314eb9f94a6710ab192bfadaed75391874a1b5f29ae0ae79c94c'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, limit=4 << 20):
    if not path.is_absolute() or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Absolute nonsymlink source required')
    before = path.stat()
    if not path.is_file() or before.st_nlink != 1 or not 0 <= before.st_size <= limit:
        raise ValueError('Bounded regular original required')
    body = path.read_bytes()
    after = path.stat()
    for key in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink'):
        if getattr(before, key) != getattr(after, key):
            raise ValueError('Original changed while read')
    if len(body) != before.st_size:
        raise ValueError('Complete original length required')
    return body


def save(name, body):
    path = OUT / name
    with path.open('xb') as file:
        file.write(body)
        file.flush()
        os.fsync(file.fileno())
    if read(path, max(len(body), 1)) != body:
        raise ValueError('Written original differs')
    return {'path': str(path), **pin(body)}


def record(name, value):
    return save(name, (json.dumps(value, sort_keys=True, separators=(',', ':'),
                                 ensure_ascii=True, allow_nan=False) + '\n').encode())


def source_snapshot():
    manifest_raw = read(SOURCE / 'SOURCE_MANIFEST.json')
    if pin(manifest_raw)['sha256'] != SOURCE_SHA:
        raise ValueError('Installed complete N7 source manifest changed')
    files = json.loads(manifest_raw)['files']
    snapshot = {}
    for name, expected in files.items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('Canonical manifest member')
        actual = pin(read(SOURCE / name))
        if actual != expected:
            raise ValueError('Installed source changed: ' + name)
        snapshot[name] = actual
    snapshot['SOURCE_MANIFEST.json'] = pin(manifest_raw)
    return snapshot


started = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (120, 135))
raw = sys.stdin.buffer.read(4097)
if len(raw) != 1391 or pin(raw)['sha256'] != INPUT_SHA:
    raise ValueError('The exact root-adopted preparation input is required')
if sys.executable != '/usr/bin/python3.14' or sys.version_info[:3] != (3, 14, 4):
    raise ValueError('The original N7 Python entry/version is required')
before = source_snapshot()
entry = SOURCE / 'source/prepare_public_plan.py'
if pin(read(entry)) != {'bytes': 2799, 'sha256': ENTRY_SHA}:
    raise ValueError('Original metadata entry changed')
if any(p.is_symlink() for p in (OUT, *OUT.parents)):
    raise ValueError('Owned nonsymlink preparation directory required')
OUT.mkdir(mode=0o700, exist_ok=False)
record('INTENT.json', {'schema': 'ndu.n7.root-public-plan-intent.v1',
    'metadata_only': True, 'input': pin(raw), 'source_manifest_sha256': SOURCE_SHA,
    'producer_pin_choice': 'complete original window SOURCE_MANIFEST.json',
    'rule_pin_choice': 'complete original window PROTOCOL_ZH.md',
    'no_window_encoder_generation_target_calls': True, 'automatic_retry': False})
save('ROOT_PREPARATION_INPUT.json', raw)
record('SOURCE_BEFORE.json', before)
args = ['/usr/bin/python3.14', '-I', '-B', str(entry), '--input',
        str(OUT / 'ROOT_PREPARATION_INPUT.json'), '--input-bytes', '1391',
        '--input-sha256', INPUT_SHA, '--output', str(OUT / 'PREPARATION_PLAN.json')]
record('CHILD_REQUEST.json', {'argv': args, 'cwd': str(ROOT), 'timeout_seconds': 150})
failure, returncode, stdout, stderr = None, None, b'', b''
child_started = time.monotonic()
try:
    child = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=150, check=False)
    returncode, stdout, stderr = child.returncode, child.stdout, child.stderr
except subprocess.TimeoutExpired as error:
    stdout, stderr = error.stdout or b'', error.stderr or b''
    failure = {'type': type(error).__name__, 'message': str(error), 'timeout': True}
except BaseException as error:
    failure = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
child_wall = time.monotonic() - child_started
save('STDOUT.original', stdout)
save('STDERR.original', stderr)
after = None
try:
    after = source_snapshot()
    record('SOURCE_AFTER.json', after)
except BaseException as error:
    failure = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
products = {}
for name in ('PREPARATION_PLAN.json', 'PREPARATION_PLAN.json.ENCODER_LOCK_ADMISSION.original.json'):
    if (OUT / name).exists():
        products[name] = {'path': str(OUT / name), **pin(read(OUT / name))}
passed = failure is None and returncode == 0 and before == after and len(products) == 2
process = {'schema': 'ndu.n7.root-public-plan-process.v1', 'passed': passed,
    'child_exit_code': returncode, 'failure': failure, 'child_wall_seconds': child_wall,
    'wall_seconds_before_final_record': time.monotonic() - started,
    'stdout_bytes': len(stdout), 'stderr_bytes': len(stderr),
    'source_files_before_after_equal': before == after, 'source_files': len(before),
    'products': products, 'window_encoder_generation_target_calls': 0,
    'metadata_prepare_invocations': 1, 'automatic_retry': False}
record('PROCESS.json', process)
print(json.dumps(process, sort_keys=True, ensure_ascii=True))
raise SystemExit(0 if passed else 1)
