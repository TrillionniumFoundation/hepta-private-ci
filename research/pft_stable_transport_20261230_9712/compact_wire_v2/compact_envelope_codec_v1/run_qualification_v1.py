"""One bounded qualification child tree; no automatic retry or overwrite."""
import argparse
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
LIMITS = {'address_space_bytes': 512 * 1024 * 1024, 'cpu_seconds': 45,
          'group_wall_seconds': 60, 'per_file_bytes': 8 * 1024 * 1024,
          'single_cpu': True, 'threads': 1, 'nice_at_least': 15}


def constrain():
    os.setsid()
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    current = os.getpriority(os.PRIO_PROCESS, 0)
    if current < 15:
        os.nice(15 - current)
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS['address_space_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (LIMITS['cpu_seconds'],) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS['per_file_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def source_scan(records):
    actual, errors = {}, {}
    for key, expected in records.items():
        try:
            data = Path(expected['path']).read_bytes()
            row = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
            actual[key] = row
            if any(row[name] != expected[name] for name in row):
                raise ValueError('frozen source identity mismatch')
        except BaseException as error:
            errors[key] = {'type': type(error).__name__, 'error': str(error)}
    return actual, errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze-sha256', required=True)
    args = parser.parse_args()
    freeze_path = ROOT / 'QUALIFICATION_FREEZE_V1.json'
    frozen_bytes = freeze_path.read_bytes()
    if hashlib.sha256(frozen_bytes).hexdigest() != args.freeze_sha256:
        raise ValueError('qualification freeze identity mismatch')
    freeze = json.loads(frozen_bytes)
    if freeze['schema'] != 'hepta.affine-envelope.binary-qualification-freeze.v1':
        raise ValueError('qualification freeze schema')
    directory = ROOT / 'qualification_v1'
    directory.mkdir(mode=0o700, exist_ok=False)
    os.umask(0o077)
    started, cpu = time.perf_counter(), time.process_time()
    old = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {'schema': 'hepta.affine-envelope.binary-qualification-operator.v1',
              'status': 'running', 'limits': LIMITS, 'freeze_sha256': args.freeze_sha256,
              'child_attempted': False, 'child_started': False, 'terminal_received': False,
              'actual_NPZ_reads': 0, 'actual_private_message_reads': 0,
              'candidate_constructions': 0, 'model_forwards': 0, 'network_experiments': 0,
              'automatic_retries': 0}
    child, child_started = None, None
    try:
        result['source_before'], result['source_before_errors'] = source_scan(freeze['files'])
        if result['source_before_errors']:
            raise ValueError('pre-execution source binding failed')
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0',
                   OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
        result['child_attempted'] = True
        child_started = time.perf_counter()
        with (directory / 'RESULTS.json').open('xb') as stdout, (directory / 'STDERR.log').open('xb') as stderr:
            child = subprocess.Popen([sys.executable, '-B', str(ROOT / 'test_compact_codec_v1.py')],
                cwd=ROOT, env=env, stdout=stdout, stderr=stderr, preexec_fn=constrain)
            result.update(child_started=True, child_pid=child.pid)
            try:
                result['exit_code'] = child.wait(timeout=LIMITS['group_wall_seconds'])
                result['terminal_received'] = True
            except subprocess.TimeoutExpired:
                result['timed_out'] = True
                raise
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
                    result.update(group_killed=True, terminal_received=True)
                result['whole_child_tree_wall_seconds'] = time.perf_counter() - child_started
        controls = json.loads((directory / 'RESULTS.json').read_bytes())
        result['counts'] = controls['counts']
        if result['exit_code'] != 0 or controls['status'] != 'passed':
            raise ValueError('synthetic qualification failed; preserve this attempt')
        result['status'] = 'passed'
    except BaseException as error:
        result.update(status='failed', error_type=type(error).__name__, error=str(error))
    finally:
        result['source_after'], result['source_after_errors'] = source_scan(freeze['files'])
        result['sources_unchanged'] = result.get('source_before') == result['source_after'] and not result['source_after_errors']
        try:
            result['freeze_unchanged'] = freeze_path.read_bytes() == frozen_bytes
        except BaseException as error:
            result['freeze_unchanged'] = False
            result['freeze_final_error'] = {'type': type(error).__name__, 'error': str(error)}
        if not result['freeze_unchanged'] or not result['sources_unchanged']:
            result['status'] = 'failed'
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(whole_child_tree_cpu_seconds=usage.ru_utime + usage.ru_stime - old.ru_utime - old.ru_stime,
                      waited_process_peak_rss_kib=usage.ru_maxrss,
                      operator_self_cpu_seconds=time.process_time() - cpu,
                      whole_operator_wall_seconds=time.perf_counter() - started)
        result['outputs'] = {}
        for name in ('RESULTS.json', 'STDERR.log'):
            path = directory / name
            if path.exists():
                data = path.read_bytes()
                result['outputs'][name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        with (directory / 'OPERATOR_RECEIPT.json').open('x') as handle:
            json.dump(result, handle, sort_keys=True, indent=2)
            handle.write('\n')
    print(json.dumps({'status': result['status'], 'exit_code': result.get('exit_code'),
                      'counts': result.get('counts'), 'whole_child_tree_wall_seconds': result.get('whole_child_tree_wall_seconds'),
                      'whole_child_tree_cpu_seconds': result['whole_child_tree_cpu_seconds']}))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
