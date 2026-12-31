"""Finite read-only diagnostic with retained terminal facts."""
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


def pin(path):
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 15))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * 1024**2, 2 * 1024**2))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)


def empty(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    return False


def main():
    raw_plan = (ROOT / 'RUN_PLAN_V31.json').read_bytes()
    plan = json.loads(raw_plan)
    assert pin(Path(sys.executable).resolve()) == plan['interpreter']['pin']
    assert all(pin(ROOT / row['path']) == row['pin'] for row in plan['inputs'])
    out = ROOT / 'actual-v31-v1'
    out.mkdir()
    with (out / 'PLAN.original.json').open('xb') as handle:
        handle.write(raw_plan)
    start = time.monotonic_ns()
    sent = []
    timed_out = False
    argv = [sys.executable, '-I', '-B', str(ROOT / 'diagnose_v31.py')]
    env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
           'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
           'NUMEXPR_NUM_THREADS': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    with (out / 'stdout.log').open('xb') as stdout, (out / 'stderr.log').open('xb') as stderr:
        process = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                                   start_new_session=True, preexec_fn=limits)
        with (out / 'STARTED.json').open('x') as handle:
            json.dump({'argv': argv, 'pid': process.pid, 'start_monotonic_ns': start}, handle)
            handle.flush(); os.fsync(handle.fileno())
        try:
            code = process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            sent.append('SIGTERM')
            try:
                code = process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                sent.append('SIGKILL')
                code = process.wait(timeout=5)
    unchanged = all(pin(ROOT / row['path']) == row['pin'] for row in plan['inputs'])
    report = {'schema': 'a053.v31.exact-diagnostic-terminal', 'argv': argv,
              'pid': process.pid, 'exit_code': code, 'direct_child_reaped': process.poll() is not None,
              'group_empty': empty(process.pid), 'timed_out': timed_out, 'signals': sent,
              'elapsed_seconds': (time.monotonic_ns() - start) / 1e9,
              'frozen_source_inputs_unchanged': unchanged,
              'plan_unchanged': (ROOT / 'RUN_PLAN_V31.json').read_bytes() == raw_plan,
              'stdout': pin(out / 'stdout.log'), 'stderr': pin(out / 'stderr.log'),
              'new_model_calls': 0, 'new_solver_calls': 0, 'automatic_retry': False}
    report['execution_complete'] = (code == 0 and report['direct_child_reaped'] and report['group_empty']
                                    and not timed_out and not sent and unchanged and report['plan_unchanged'])
    with (out / 'TERMINAL.json').open('x') as handle:
        json.dump(report, handle, indent=2)
        handle.write('\n'); handle.flush(); os.fsync(handle.fileno())
    print(json.dumps({key: report[key] for key in ('execution_complete', 'exit_code', 'group_empty',
                     'elapsed_seconds', 'new_solver_calls', 'new_model_calls')}), flush=True)
    return 0 if report['execution_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
