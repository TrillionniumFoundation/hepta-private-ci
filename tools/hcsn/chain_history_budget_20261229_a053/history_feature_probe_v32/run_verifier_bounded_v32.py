"""Bounded independent readback; never invokes a proposal solver or model."""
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
OUT = ROOT / 'actual-v32-v1'


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(15)


def empty(pgid):
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return True
    return False


def main():
    plan = json.loads((ROOT / 'RUN_PLAN_V32.json').read_bytes())
    assert pin(Path(sys.executable).resolve()) == plan['interpreter']['pin']
    assert all(pin(ROOT / row['path']) == row['pin'] for row in plan['inputs'])
    assert json.loads((OUT / 'TERMINAL.json').read_bytes())['execution_complete'] is True
    originals = {str(path): pin(path) for path in OUT.rglob('*') if path.is_file()}
    start = time.monotonic_ns()
    sent = []
    timed_out = False
    argv = [sys.executable, '-I', '-B', str(ROOT / 'verify_v32.py')]
    env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
           'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
           'NUMEXPR_NUM_THREADS': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    with (OUT / 'verification.stdout.log').open('xb') as stdout, (OUT / 'verification.stderr.log').open('xb') as stderr:
        process = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                                   start_new_session=True, preexec_fn=limits)
        try:
            code = process.wait(timeout=30)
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
    unchanged = all(pin(Path(path)) == before for path, before in originals.items())
    source_unchanged = all(pin(ROOT / row['path']) == row['pin'] for row in plan['inputs'])
    report = {'schema': 'a053.v32.independent-verification-terminal', 'argv': argv,
              'pid': process.pid, 'exit_code': code, 'direct_child_reaped': process.poll() is not None,
              'group_empty': empty(process.pid), 'timed_out': timed_out, 'signals': sent,
              'elapsed_seconds': (time.monotonic_ns() - start) / 1e9,
              'originals_unchanged': unchanged, 'original_pins': originals,
              'frozen_source_inputs_unchanged': source_unchanged,
              'stdout': pin(OUT / 'verification.stdout.log'), 'stderr': pin(OUT / 'verification.stderr.log'),
              'new_model_calls': 0, 'new_solver_calls': 0, 'automatic_retry': False}
    report['execution_complete'] = (code == 0 and report['direct_child_reaped'] and report['group_empty']
                                    and not timed_out and not sent and unchanged and source_unchanged)
    with (OUT / 'VERIFICATION_TERMINAL.json').open('x') as handle:
        json.dump(report, handle, indent=2)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({key: report[key] for key in ('execution_complete', 'exit_code', 'group_empty',
                     'elapsed_seconds', 'new_solver_calls', 'new_model_calls')}), flush=True)
    return 0 if report['execution_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
