"""Single-use box/action-pair supervisor; no retries or model execution."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import shutil
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    if not __debug__:
        raise RuntimeError('optimized Python is outside the frozen contract')
    resource.setrlimit(resource.RLIMIT_CPU, (3, 10))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    available = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(available)})
    if shutil.disk_usage(ROOT).free < 64 * 1024**2:
        raise RuntimeError('insufficient scratch before unique dispatch')
    freeze_raw = (ROOT / 'SOURCE_FREEZE.json').read_bytes()
    freeze = json.loads(freeze_raw)
    for name, expected in freeze['files'].items():
        if pin((ROOT / name).read_bytes()) != expected:
            raise ValueError('frozen source/input identity changed')
    if (ROOT / 'run').exists():
        raise ValueError('existing output is not restartable')
    intent = {'request_id': 'wsp25-7b12-schur-box-pair-v1',
              'source_freeze': pin(freeze_raw), 'dispatch_attempt_bound': [0, 1],
              'backend': 'LOCAL_EXACT_SCALAR_AUDIT_NO_MODEL_OR_GRAPH_EXECUTION',
              'child_CPU_soft_hard_seconds': [5, 8], 'child_wall_seconds': 12,
              'launcher_CPU_soft_hard_seconds': [3, 10], 'outer_wall_seconds': 15,
              'address_space_bytes': 2 * 1024**3, 'single_CPU': True,
              'new_original_model_DP_gradient_world_entropy_calls': [0] * 5,
              'automatic_retries': 0}
    put(ROOT / 'RUN_INTENT.json', intent)
    previous = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu, wall = time.process_time(), time.monotonic()
    outcome = {'scientific_completed': False, 'subprocess_attempts': 1, 'automatic_retries': 0,
               'intent': pin((ROOT / 'RUN_INTENT.json').read_bytes())}
    with (ROOT / 'stdout.log').open('xb') as out, (ROOT / 'stderr.log').open('xb') as err:
        child = None
        try:
            child = subprocess.Popen([sys.executable, '-B', str(ROOT / 'driver.py'), '--parent-pid', str(os.getpid())],
                                     cwd=ROOT, stdout=out, stderr=err, start_new_session=True)
            put(ROOT / 'PROCESS_STARTED.json', {'pid': child.pid, 'request_id': intent['request_id']})
            outcome['returncode'] = child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            outcome['outer_timeout'] = True
            os.killpg(child.pid, signal.SIGKILL); outcome['returncode'] = child.wait()
        except BaseException as error:
            outcome['launcher_failure_type'] = type(error).__name__
            outcome['returncode'] = None
        finally:
            if child is not None and child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL); child.wait()
            out.flush(); os.fsync(out.fileno()); err.flush(); os.fsync(err.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    outcome.update(child_CPU_seconds=after.ru_utime + after.ru_stime - previous.ru_utime - previous.ru_stime,
                   launcher_window_CPU_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - wall)
    outcome['artifacts'] = {}
    try:
        raw = (ROOT / 'run/RESULT.json').read_bytes()
        report = json.loads(raw)
        if raw != (ROOT / 'run/SUMMARY.json').read_bytes():
            raise ValueError('summary/result mismatch')
        for name, expected in report['artifacts'].items():
            actual = pin((ROOT / 'run' / name).read_bytes())
            if actual != expected:
                raise ValueError('result artifact mismatch')
            outcome['artifacts']['run/' + name] = actual
        outcome['artifacts']['run/RESULT.json'] = pin(raw)
        outcome['scientific_completed'] = (outcome['returncode'] == 0 and report['completed'] is True and
            report['active_bounds'] == {} and report['completed_arms'] == 14 and
            report['reused_prior_certificate_verified'] is True and report['synthetic_qualification_passed'] is True and
            len(report['arms']) == 14 and report['saved_words_counters']['L1_absolute_summation_terms'] == 8736 and
            report['saved_words_counters']['action_pair_certificates_completed'] == 210 and
            report['saved_words_counters']['Q80_root_bounds_completed'] == 56)
    except BaseException as error:
        outcome['collection_failure_type'] = type(error).__name__
    for name in ['stdout.log', 'stderr.log', 'run/SUMMARY.json']:
        path = ROOT / name
        outcome['artifacts'][name] = pin(path.read_bytes()) if path.is_file() else None
    put(ROOT / 'EXECUTION_RECEIPT.json', outcome)
    print(json.dumps({key: outcome[key] for key in ['scientific_completed', 'returncode', 'child_CPU_seconds', 'wall_seconds']}, sort_keys=True))


if __name__ == '__main__':
    main()
