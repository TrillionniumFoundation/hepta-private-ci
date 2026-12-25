"""Execute the frozen training-only grid once and retain process-level cost."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import resource
import subprocess
import sys
import time

TASK = Path('/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-newton-v2-qualification-20261218')
WORKER = Path('/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-worker-qualification-v5')
OLD_FIT = Path('/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit')
AUDIT = Path('/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-sealed-audit-b903770e-v1/SELECTION_INDEPENDENT_AUDIT.json')
EXECUTION = TASK / 'training_v2_execution_01'
OUTPUT = TASK / 'training_v2_01'

def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()

def new_json(path, value):
    with path.open('x', encoding='utf-8') as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def main():
    pins = {
        str(OLD_FIT / 'SELECTION_FROZEN.json'): 'b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8',
        str(AUDIT): 'c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007',
        str(WORKER / 'SOURCE_FREEZE.json'): 'ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91',
        str(TASK / 'NEWTON_SOURCE_FREEZE.json'): '36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba',
        str(TASK / 'qualification_v2_01/QUALIFICATION.json'): '2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21',
    }
    for path, expected in pins.items():
        if sha(path) != expected:
            raise ValueError('frozen prerequisite mismatch: ' + path)
    qualification = json.loads((TASK / 'qualification_v2_01/QUALIFICATION.json').read_text())
    if not (qualification['successful'] and qualification['tests_run'] == 16 and
            qualification['failures'] == qualification['errors'] == qualification['skipped'] == 0 and
            qualification['sources_unchanged']):
        raise ValueError('target sixteen-test prerequisite not met')
    if OUTPUT.exists():
        raise FileExistsError(str(OUTPUT))
    EXECUTION.mkdir(mode=0o700, exist_ok=False)
    sources = ['ce_newton_reference.py', 'natural_newton_training.py',
               'test_ce_newton_reference.py', 'qualify_newton_against_v5.py']
    before = {name: sha(TASK / name) for name in sources}
    command = [sys.executable, '-B', str(TASK / 'natural_newton_training.py'),
        '--selection', str(OLD_FIT / 'SELECTION_FROZEN.json'),
        '--selection-sha256', pins[str(OLD_FIT / 'SELECTION_FROZEN.json')],
        '--original-selection-audit', str(AUDIT),
        '--original-selection-audit-sha256', pins[str(AUDIT)],
        '--original-source-freeze', str(WORKER / 'SOURCE_FREEZE.json'),
        '--worker-source', str(WORKER),
        '--supplement-manifest', str(TASK / 'NEWTON_SOURCE_FREEZE.json'),
        '--supplement-manifest-sha256', pins[str(TASK / 'NEWTON_SOURCE_FREEZE.json')],
        '--out', str(OUTPUT)]
    plan = {'schema': 'pft.newton-v2.training-execution-plan.v1', 'command': command,
        'prerequisite_sha256': pins, 'source_before': before, 'started_utc': now(),
        'execution_wrapper_sha256': sha(__file__),
        'environment': {key: os.environ.get(key) for key in
                        ['OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'PYTHONPATH']},
        'scope': 'Frozen nine-candidate training-only supplement; no model or calibration/test tensors.'}
    new_json(EXECUTION / 'PLAN.json', plan)
    started = time.perf_counter()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with (EXECUTION / 'worker.stdout').open('xb', buffering=0) as out_handle, \
            (EXECUTION / 'worker.stderr').open('xb', buffering=0) as err_handle:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=err_handle)
        for line in iter(process.stdout.readline, b''):
            out_handle.write(line)
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
        process.stdout.close()
        exit_code = process.wait()
    wall = time.perf_counter() - started
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = {name: sha(TASK / name) for name in sources}
    after_pins = {path: sha(path) for path in pins}
    seal = OUTPUT / 'NEWTON_TRAINING_FROZEN.json'
    receipt = {'schema': 'pft.newton-v2.training-execution.v1', 'plan': plan,
        'exit_code': exit_code, 'wall_seconds': wall,
        'cpu_user_seconds': usage.ru_utime - usage_before.ru_utime,
        'cpu_system_seconds': usage.ru_stime - usage_before.ru_stime,
        'maximum_child_rss_kib': usage.ru_maxrss,
        'source_after': after, 'sources_unchanged': before == after,
        'prerequisite_after_sha256': after_pins, 'prerequisites_unchanged': after_pins == pins,
        'worker_stdout_sha256': sha(EXECUTION / 'worker.stdout'),
        'worker_stderr_sha256': sha(EXECUTION / 'worker.stderr'),
        'training_seal_sha256': sha(seal) if seal.is_file() else None,
        'finished_utc': now(),
        'cost_scope': 'Child process wall includes startup/import/training/grid reports/final seal; wrapper prerequisite checks and remote deployment are separate.'}
    new_json(EXECUTION / 'EXECUTION_RECEIPT.json', receipt)
    print(json.dumps({'phase': 'training_supplement_execution_finished', 'receipt': receipt}, sort_keys=True), flush=True)
    if exit_code != 0 or before != after or after_pins != pins:
        raise SystemExit(exit_code if exit_code != 0 else 2)

if __name__ == '__main__':
    main()
