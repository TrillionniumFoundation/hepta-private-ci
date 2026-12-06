import os
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
import sys
sys.path.insert(0, '/tmp/weightcode-repro-67ad8f')
from pathlib import Path
import hashlib
import json
import platform
import resource
import subprocess
import time
import traceback
import numpy as np
from weightcode.examples import scan
from weightcode.examples.fetch import HF_REVISION, HF_SHA256SUMS_SHA256
from weightcode.data import scan as data_scan
from weightcode.sandbox.program import UnisolatedRunner

out = Path('/tmp/weightcode-repro-out-67ad8f')
started = time.perf_counter()
manifest = {
    'schema': 'hepta.external_reproduction.v1',
    'source_url': 'https://github.com/Gen-Verse/WeightCode',
    'source_sha': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd='/tmp/weightcode-repro-67ad8f', text=True).strip(),
    'hf_revision': HF_REVISION,
    'hf_sha256sums_sha256': HF_SHA256SUMS_SHA256,
    'scan_commit': data_scan.SCAN_COMMIT,
    'program_sha256': scan.PROGRAM_SHA256,
    'test_sha256': scan.TEST_SHA256,
    'python': sys.version,
    'numpy': np.__version__,
    'platform': platform.platform(),
    'threads': 1,
    'gpu': False,
    'llm_calls': 0,
    'run_kind': 'published_program_replay_not_new_program_discovery',
    'program_wall_limit_seconds': 180,
    'overall_shell_wall_limit_seconds': 300,
    'source_changes': [],
}
original_replay = scan.replay_session
def budgeted_replay(*args, **kwargs):
    kwargs['wall_s'] = 180.0
    return original_replay(*args, **kwargs)
scan.replay_session = budgeted_replay
try:
    runner = UnisolatedRunner(python=Path(sys.executable), memory_bytes=8 * 2**30, threads=1)
    result = scan.run(out, runner)
    manifest['result'] = result
    manifest['status'] = 'pass' if result.get('matches_paper') else 'mismatch'
except BaseException as exc:
    manifest['status'] = 'failed'
    manifest['error'] = f'{type(exc).__name__}: {exc}'
    traceback.print_exc()
finally:
    manifest['wall_seconds_excluding_download'] = time.perf_counter() - started
    own = resource.getrusage(resource.RUSAGE_SELF)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    manifest['parent_cpu_seconds'] = own.ru_utime + own.ru_stime
    manifest['child_cpu_seconds'] = child.ru_utime + child.ru_stime
    manifest['parent_maxrss_kib'] = own.ru_maxrss
    manifest['child_maxrss_kib'] = child.ru_maxrss
    files = {}
    for path in sorted((out / 'downloads').rglob('*')):
        if path.is_file():
            files[str(path.relative_to(out))] = {'bytes':path.stat().st_size, 'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    manifest['input_files'] = files
    (out/'reproduction_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({k:v for k,v in manifest.items() if k not in ('input_files', 'result')}, indent=2), flush=True)
sys.exit(0 if manifest['status'] == 'pass' else 1)
