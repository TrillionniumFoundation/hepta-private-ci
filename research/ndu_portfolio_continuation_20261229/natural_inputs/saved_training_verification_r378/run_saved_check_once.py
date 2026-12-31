"""Run exactly one saved-byte verification with original streams and a hard timeout."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'owner_actual_v1'
EXPECTED = {
    'saved_tensor_reader.py': (6337, '995c97720f0eb5b06c0430fd888327ed0843697e63ff22d2cd2d969d3e7f8dc5'),
    'verify_saved_training.py': (29622, '96725eef0c117b8b7cb95894fa8ef679fb1c71bc42c58fca547518dc6cbfd564'),
}


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def save(name, value):
    data = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with (OUT / name).open('xb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


OUT.mkdir(mode=0o700, exist_ok=False)
started = time.monotonic()
result = {'schema': 'r378-independent-saved-training-owner-v1',
          'child_started': False, 'exit_code': None, 'timeout': False,
          'error': None, 'new_model_calls': 0, 'new_training_runs': 0}
try:
    sources = {}
    for name, (count, digest) in EXPECTED.items():
        sources[name] = pin((ROOT / name).read_bytes())
        if sources[name] != {'bytes': count, 'sha256': digest}:
            raise ValueError('source admission: ' + name)
    argv = [sys.executable, '-I', '-B', str(ROOT / 'verify_saved_training.py')]
    save('REQUEST.json', {'argv': argv, 'sources': sources,
                         'timeout_seconds': 150, 'stdin': 'DEVNULL'})
    with (OUT / 'STDOUT.original.txt').open('xb') as stdout, (OUT / 'STDERR.original.txt').open('xb') as stderr:
        result['child_started'] = True
        try:
            child = subprocess.run(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                   stdout=stdout, stderr=stderr, timeout=150)
            result['exit_code'] = child.returncode
        except subprocess.TimeoutExpired:
            result['timeout'] = True
        stdout.flush()
        os.fsync(stdout.fileno())
        stderr.flush()
        os.fsync(stderr.fileno())
    result['sources_after'] = {n: pin((ROOT / n).read_bytes()) for n in EXPECTED}
    if result['sources_after'] != sources:
        raise ValueError('verification sources changed')
    result['streams'] = {n: pin((OUT / n).read_bytes()) for n in
                         ('STDOUT.original.txt', 'STDERR.original.txt')}
except BaseException as error:
    result['error'] = {'type': type(error).__name__, 'message': str(error),
                       'traceback': traceback.format_exc()}
finally:
    result['wall_seconds'] = time.monotonic() - started
    save('OWNER_RESULT.json', result)
    print(json.dumps(result, sort_keys=True), flush=True)
sys.exit(0 if result['exit_code'] == 0 and not result['timeout'] and result['error'] is None else 1)
