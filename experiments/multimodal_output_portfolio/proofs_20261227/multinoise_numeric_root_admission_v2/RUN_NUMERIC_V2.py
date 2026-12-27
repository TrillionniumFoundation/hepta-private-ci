"""Bind one published manufactured NDU experiment to exact source and runtime words."""
from pathlib import Path
import hashlib
import json
import os
import platform
import re
import resource
import runpy
import shutil
import sys

ROOT = Path('/home/qian-qi/work/ndu-multinoise-manufactured-29c21622-20261226-v1')
CANDIDATE = '77775089bf54f42b0f43c192321dbe128f32407639f15a734287639760b41258'

def identity(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16 << 20:
        raise ValueError('Bounded regular source/runtime file required')
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise OSError('Complete preflight readback mismatch')

def main():
    if len(sys.argv) != 2 or re.fullmatch('[0-9a-f]{64}', sys.argv[1]) is None:
        raise ValueError('Exactly one actual publication SHA256')
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (220, 230))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if Path(__file__) != ROOT / 'RUN_NUMERIC_V2.py' or Path.cwd() != ROOT:
        raise ValueError('Fixed existing owned root')
    pub_path = ROOT / 'PUBLICATION_NUMERIC_V2.json'
    if identity(pub_path)['sha256'] != sys.argv[1]:
        raise ValueError('Publication original hash')
    pub = json.loads(pub_path.read_bytes())
    if (pub.get('schema') != 'ndu.multinoise.numeric-publication.v2'
        or pub.get('publication_verified') is not True
        or pub.get('authorize_once') != 'first_numeric_v2'
        or pub.get('automatic_retry') is not False
        or re.fullmatch('[0-9a-f]{40}', pub.get('commit', '')) is None
        or re.fullmatch('[0-9a-f]{40}', pub.get('tree', '')) is None):
        raise ValueError('One actual published execution required')
    names = ('numerical_study_v2.py', 'RUN_NUMERIC_V2.py', 'ENVIRONMENT_LOCK_V2.json')
    files = {name: identity(ROOT / name) for name in names}
    if files != pub['files'] or files['numerical_study_v2.py']['sha256'] != CANDIDATE:
        raise ValueError('Exact v2 source identities')
    lock = json.loads((ROOT / 'ENVIRONMENT_LOCK_V2.json').read_bytes())
    observed = {name: identity(Path(row['path'])) for name, row in lock['files'].items()}
    if (sys.executable != '/usr/bin/python3.14' or platform.python_version() != lock['python_version']
        or any(observed[name] != {k: row[k] for k in ('bytes', 'sha256')} for name, row in lock['files'].items())):
        raise ValueError('Pinned selected interpreter/NumPy words')
    import numpy as np
    if np.__version__ != lock['numpy_version'] or np.__file__ != lock['numpy_origin']:
        raise ValueError('Imported NumPy version/origin mismatch')
    free = shutil.disk_usage(ROOT).free
    if free < 256 << 20:
        raise ValueError('Numeric output disk reserve')
    save(ROOT / 'NUMERIC_V2_ADMISSION.original.json', {
        'publication_sha256': sys.argv[1], 'commit': pub['commit'], 'files': files,
        'normal_job_id': os.environ.get('HEPTA_RUNTIME_JOB_ID'),
        'selected_runtime_files': observed, 'numpy_version': np.__version__,
        'numpy_origin': np.__file__, 'free_bytes': free,
        'scope': 'Selected runtime files only; no complete dependency closure claim.',
        'AS': 2 << 30, 'CPU_soft_hard': [220, 230], 'external_wall_cap': 240,
        'automatic_retry': False})
    source = ROOT / 'numerical_study_v2.py'
    sys.argv = [str(source), str(ROOT / 'first_numeric_v2')]
    runpy.run_path(str(source), run_name='__main__')

if __name__ == '__main__':
    main()
