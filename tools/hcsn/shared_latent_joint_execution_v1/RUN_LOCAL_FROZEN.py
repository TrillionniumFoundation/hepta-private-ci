"""Explicit provisional local owner; does not claim a normal provider receipt."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

SOURCE = Path('/tmp/ndu_joint_r370_282018_v1/JOINT_LINK_CPU600.py')
OUTPUT = Path('/tmp/ndu_joint_actual_local_r370_282018_v1')
EXPECTED = {'bytes': 10791, 'sha256': '5618d2ee21b579783ca2565d55da7b567ed4d833fd8cb26aa18e81a3e68fb94c'}


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (600, 600))
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
    resource.setrlimit(resource.RLIMIT_FSIZE, (100663296, 100663296))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def main():
    if pin(SOURCE) != EXPECTED:
        raise ValueError('externally frozen wrapper changed')
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    environment = os.environ.copy()
    environment['HEPTA_PRIVATE_INPUT_ROOT'] = '/tmp'
    argv = [sys.executable, '-E', '-s', '-B', str(SOURCE)]
    receipt = {'schema': 'hepta.shared_latent_joint.local_owner.v1',
               'execution_environment': 'local_provisional_fallback',
               'normal_provider_qualification_complete': False,
               'normal_hepta_runtime_or_colab_request_dispatched': False,
               'reason': 'direct owner recovery unconfirmed; old unknown operations not replayed',
               'wrapper_pin': EXPECTED, 'argv': argv, 'wall_timeout_seconds': 400,
               'cpu_seconds': 600, 'memory_bytes': 2147483648,
               'returncode': None, 'timeout': False, 'wrapper_unchanged': None}
    started = time.monotonic()
    try:
        with (OUTPUT / 'OWNER.stdout').open('xb') as out, (OUTPUT / 'OWNER.stderr').open('xb') as err:
            done = subprocess.run(argv, cwd=OUTPUT, env=environment, stdout=out, stderr=err,
                                  preexec_fn=limits, timeout=400)
            receipt['returncode'] = done.returncode
    except subprocess.TimeoutExpired:
        receipt['timeout'] = True
    finally:
        receipt['elapsed_seconds'] = time.monotonic() - started
        receipt['wrapper_unchanged'] = pin(SOURCE) == EXPECTED
        receipt['logs'] = {name: pin(OUTPUT / name) for name in ('OWNER.stdout', 'OWNER.stderr')}
        with (OUTPUT / 'LOCAL_OWNER_RECEIPT.json').open('x') as handle:
            json.dump(receipt, handle, sort_keys=True, indent=2)
            handle.write('\n')
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt['returncode'] == 0 and receipt['wrapper_unchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
