"""One bounded synthetic qualification subprocess with complete outer cost."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
NAMES = ['aggregate_binding.py', 'aggregate_runner.py', 'aggregate_operator.py', 'test_aggregate_binding.py', 'qualification_operator.py', '../all_kappa_storage_v1/all_kappa_bounds.py', '../all_kappa_storage_v1/THEORY_ZH.md', '../kappa_gain_bound_v1/compute_actual_gain_bound.py', '../kappa_gain_bound_v1/THEORY_ZH.md', '../convex_joint_peer_v1/AGGREGATE_KAPPA_GAIN_BOUND_V1_ZH.md']
PROFILE = {'cpus': 1, 'threads': 1, 'address_space_bytes': 512 * 1024 * 1024,
           'file_bytes': 64 * 1024 * 1024, 'cpu_seconds': 30, 'wall_seconds': 40}


def sources():
    return {name: {'bytes': len((data := (ROOT / name).read_bytes())),
                   'sha256': hashlib.sha256(data).hexdigest()} for name in NAMES}


def constrain():
    os.setsid()
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (PROFILE['address_space_bytes'], PROFILE['address_space_bytes']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (PROFILE['file_bytes'], PROFILE['file_bytes']))
    resource.setrlimit(resource.RLIMIT_CPU, (PROFILE['cpu_seconds'], PROFILE['cpu_seconds']))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def main():
    output = ROOT / 'qualification_v1'
    output.mkdir(exist_ok=False)
    start = time.monotonic()
    usage0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {'schema': 'hepta.all-kappa-storage.aggregate-binding-qualification-operator.v1',
               'status': 'starting', 'profile': PROFILE, 'science_auto_retries': 0,
               'subprocess_attempted': 0, 'subprocess_started': 0, 'subprocess_completed': 0,
               'model_forwards': 0, 'real_NPZ_reads': 0, 'actual_candidate_constructions': 0,
               'prior_mathematical_qualification_not_repeated': True}
    process = None
    try:
        receipt['source_before'] = sources()
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0',
                           OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
        receipt['subprocess_attempted'] += 1
        with (output / 'CONTROLS.json').open('wb') as stdout, (output / 'STDERR.txt').open('wb') as stderr:
            process = subprocess.Popen([sys.executable, '-B', str(ROOT / 'test_aggregate_binding.py')],
                                       cwd=ROOT, env=environment, stdout=stdout, stderr=stderr,
                                       preexec_fn=constrain)
            receipt['subprocess_started'] += 1
            try:
                exit_code = process.wait(timeout=PROFILE['wall_seconds'])
                receipt['subprocess_completed'] += 1
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                receipt['hard_termination'] = True
                receipt['partial_child_work_may_be_unknown'] = True
                raise TimeoutError('qualification wall limit exceeded')
        receipt['exit_code'] = exit_code
        receipt['source_after'] = sources()
        receipt['sources_unchanged'] = receipt['source_before'] == receipt['source_after']
        if not receipt['sources_unchanged']:
            raise RuntimeError('frozen source changed')
        controls = json.loads((output / 'CONTROLS.json').read_text())
        receipt['control_status'] = controls['status']
        receipt['counts'] = controls['counts']
        receipt['status'] = 'passed' if exit_code == 0 and controls['status'] == 'passed' else 'failed'
    except BaseException as error:
        receipt.update(status='failed', error_type=type(error).__name__, error=str(error))
    finally:
        usage1 = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt['whole_child_cost'] = {'wall_seconds': time.monotonic() - start,
            'cpu_user_seconds': usage1.ru_utime - usage0.ru_utime,
            'cpu_system_seconds': usage1.ru_stime - usage0.ru_stime,
            'peak_rss_kib': usage1.ru_maxrss,
            'scope': 'one qualification child including all controls; inner time is nested'}
        receipt['artifacts'] = {}
        for name in ['CONTROLS.json', 'STDERR.txt']:
            path = output / name
            if path.exists():
                data = path.read_bytes()
                receipt['artifacts'][name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        (output / 'OPERATOR_RECEIPT.json').write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
