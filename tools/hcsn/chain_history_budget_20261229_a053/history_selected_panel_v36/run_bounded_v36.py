"""Execute the frozen single selected-field retained-subsequent-panel check once and retain its full terminal evidence."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / 'RUN_PLAN_V36.json'
OUT = ROOT / 'actual-v36-v1'


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def store(path, value):
    with path.open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (40, 45))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)


def group_empty(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    return False


def main():
    plan = json.loads(PLAN.read_bytes())
    assert plan['scope'] == 'one CAL-selected HCSN field on retained subsequent panel; zero solver or trajectories'
    assert plan['candidate_evaluations'] == 1 and plan['budget'] == 4
    assert pin(Path(sys.executable).resolve()) == plan['interpreter']['pin']
    assert all(pin(ROOT / r['path']) == r['pin'] for r in plan['inputs'])
    assert os.statvfs(ROOT).f_bavail * os.statvfs(ROOT).f_frsize >= 32 * 1024**2
    OUT.mkdir(exist_ok=False)
    with (OUT / 'PLAN.original.json').open('xb') as f:
        f.write(PLAN.read_bytes())
        f.flush()
        os.fsync(f.fileno())
    argv = [sys.executable, '-I', '-B', str(ROOT / 'evaluate_v36.py')]
    env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
           'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
           'NUMEXPR_NUM_THREADS': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    store(OUT / 'DISPATCH_INTENT.json', {'argv': argv, 'cwd': str(ROOT), 'environment': env,
          'wall_seconds': 60, 'cpu_soft_hard_seconds': [40, 45], 'address_space_bytes': 1024**3,
          'file_size_bytes': 4 * 1024**2, 'one_cpu_affinity': True, 'blas_threads': 1,
          'aggregate_memory_budget_claimed': False, 'automatic_retry': False})
    start = time.monotonic_ns()
    sent = []
    timed_out = False
    with (OUT / 'stdout.log').open('xb') as stdout, (OUT / 'stderr.log').open('xb') as stderr:
        p = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                             start_new_session=True, preexec_fn=limits)
        store(OUT / 'STARTED.json', {'pid': p.pid, 'process_group': p.pid,
              'monotonic_ns': start, 'retry': False})
        try:
            code = p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(p.pid, signal.SIGTERM)
            sent.append('SIGTERM')
            try:
                code = p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                sent.append('SIGKILL')
                code = p.wait(timeout=5)
    unchanged = [dict(path=r['path'], before=r['pin'], after=pin(ROOT / r['path'])) for r in plan['inputs']]
    for row in unchanged:
        row['unchanged'] = row['before'] == row['after']
    outputs = []
    for path in sorted(OUT.rglob('*')):
        if path.is_file():
            outputs.append({'path': str(path.relative_to(OUT)), 'pin': pin(path)})
    report = {'schema': 'a053.v36.bounded-actual', 'exit_code': code,
              'direct_child_reaped': p.poll() is not None, 'group_empty': group_empty(p.pid),
              'timed_out': timed_out, 'signals': sent, 'elapsed_seconds': (time.monotonic_ns() - start) / 1e9,
              'input_checks': unchanged, 'outputs_before_terminal': outputs, 'new_model_calls': 0,
              'automatic_retry': False, 'scientific_acceptance_is_separate': True}
    report['execution_complete'] = (code == 0 and report['direct_child_reaped'] and report['group_empty']
                                    and not timed_out and not sent and all(r['unchanged'] for r in unchanged))
    store(OUT / 'TERMINAL.json', report)
    print(json.dumps({k: report[k] for k in ('execution_complete', 'exit_code', 'group_empty',
                      'elapsed_seconds', 'timed_out', 'new_model_calls')}), flush=True)
    return 0 if report['execution_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
