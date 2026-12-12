"""Verify the release and replay the four predeclared studies in an isolated tree."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TRIALS = [('qualify', 'RESULT.json'), ('heterogeneous', 'HETEROGENEOUS_RESULT.json'),
          ('analytic', 'ANALYTIC_RESULT.json'), ('audit_transfer', 'TRANSFER_RESULT.json')]


def verify():
    files = json.loads((HERE/'ARTIFACTS_SHA256.json').read_text())
    for name, digest in files.items():
        if Path(name).name != name or sha256((HERE/name).read_bytes()).hexdigest() != digest:
            raise ValueError('digest mismatch for '+name)
    for _, name in TRIALS:
        entry = json.loads((HERE/name).read_text())
        pin = HERE/name.replace('RESULT', 'MANIFEST')
        if not entry['passed'] or entry['manifest'] != sha256(pin.read_bytes()).hexdigest():
            raise ValueError('invalid original result '+name)
        for source, digest in json.loads(pin.read_text())['sources'].items():
            if Path(source).parent != Path('clocked_control') or files[Path(source).name] != digest:
                raise ValueError('invalid protocol binding '+source)
    print('Verified', len(files), 'release files and', len(TRIALS), 'protocol bindings', flush=True)
    return files


def replay(files, strict=True):
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', OMP_NUM_THREADS='1')
    with tempfile.TemporaryDirectory(prefix='trial-', dir=HERE) as td:
        root = Path(td)/'math'
        pkg = root/'clocked_control'
        pkg.mkdir(parents=True)
        for name in files:
            shutil.copyfile(HERE/name, pkg/name)
        for module, original in TRIALS:
            new_name = 'new_'+original
            cmd = [sys.executable, '-E', '-s', '-B', '-m', 'clocked_control.'+module, new_name]
            subprocess.run(cmd, cwd=root, env=env, check=True)
            ref = json.loads((pkg/original).read_text())
            actual = json.loads((pkg/new_name).read_text())
            for record in (ref, actual):
                record.pop('seconds')
            same = actual == ref
            print(module, 'passed', actual['passed'], 'identical except seconds', same, flush=True)
            if not actual['passed'] or (strict and not same):
                raise ValueError('reproduction mismatch in '+module)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--hashes', action='store_true', help='verify recorded digests only')
    mode.add_argument('--numerical', action='store_true',
                      help='allow platform variation if all published tests pass')
    args = parser.parse_args()
    inventory = verify()
    if not args.hashes:
        replay(inventory, strict=not args.numerical)

