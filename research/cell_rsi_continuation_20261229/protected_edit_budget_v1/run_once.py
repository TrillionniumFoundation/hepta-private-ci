"""Create-only bounded qualification. One worker launch; no retries or downloads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback
import unittest

ROOT = Path(__file__).resolve().parent
MEMORY_BYTES = 512 * 1024 * 1024
CPU_SOFT_SECONDS = 20
CPU_HARD_SECONDS = 25
WORKER_WALL_SECONDS = 25


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def limits():
    for kind, requested in [(resource.RLIMIT_AS, MEMORY_BYTES), (resource.RLIMIT_CPU, CPU_HARD_SECONDS)]:
        _, hard = resource.getrlimit(kind)
        effective = requested if hard == resource.RLIM_INFINITY else min(hard, requested)
        soft = min(CPU_SOFT_SECONDS, effective) if kind == resource.RLIMIT_CPU else effective
        resource.setrlimit(kind, (soft, effective))
    return {'address_space_bytes': list(resource.getrlimit(resource.RLIMIT_AS)),
            'cpu_seconds': list(resource.getrlimit(resource.RLIMIT_CPU)),
            'worker_wall_seconds': WORKER_WALL_SECONDS}


def identities():
    raw = (ROOT / 'SOURCE_FREEZE_V1.json').read_bytes()
    manifest = json.loads(raw)
    rows = []
    for item in manifest['files']:
        name = item['path']
        if Path(name).name != name:
            raise ValueError('FROZEN_SOURCE_LOCAL_FILENAME_REQUIRED')
        data = (ROOT / name).read_bytes()
        row = {'path': name, 'bytes': len(data), 'sha256': sha(data)}
        if row != item:
            raise ValueError('FROZEN_SOURCE_IDENTITY_MISMATCH:' + name)
        rows.append(row)
    return {'manifest_sha256': sha(raw), 'files': rows}


def worker(output):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    started, cpu = time.monotonic(), time.process_time()
    before = identities()
    protocol = json.loads((ROOT / 'PROTOCOL.json').read_text())
    import test_reference
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_reference)
    if suite.countTestCases() != protocol['expected_tests']:
        raise ValueError('PREDECLARED_TEST_COUNT_MISMATCH')
    with (output / 'test_log.txt').open('x', encoding='utf-8') as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
        stream.flush()
        os.fsync(stream.fileno())
    after = identities()
    result_data = {
        'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'skips': len(result.skipped), 'expected_tests': protocol['expected_tests'],
        'required_skips': 0, 'passed': result.wasSuccessful() and not result.skipped
            and result.testsRun == protocol['expected_tests'] and before == after,
        'failure_records': [{'test': str(test), 'traceback': text} for test, text in result.failures],
        'error_records': [{'test': str(test), 'traceback': text} for test, text in result.errors],
        'skip_records': [{'test': str(test), 'reason': reason} for test, reason in result.skipped],
        'reference_calls': test_reference.CALLS, 'outcome_counts': dict(test_reference.OUTCOMES),
        'maximum_recorded_rational_operations': test_reference.MAX_OPERATIONS,
        'maximum_recorded_work_bits': test_reference.MAX_BITS,
        'source_before': before, 'source_after': after, 'source_unchanged': before == after,
        'wall_seconds': time.monotonic() - started, 'cpu_seconds': time.process_time() - cpu,
        'python': sys.version, 'executable': sys.executable, 'platform': sys.platform,
        'scientific_model_calls': 0, 'torch_calls': 0, 'training_steps': 0,
        'cloud_requests': 0, 'native_mutations': 0, 'gpu_calls': 0
    }
    save(output / 'tests.json', result_data)
    print(json.dumps({k: result_data[k] for k in ('tests', 'failures', 'errors', 'skips', 'passed')}, sort_keys=True))
    return 0 if result_data['passed'] else 1


def supervise(output):
    if sys.platform != 'linux':
        raise RuntimeError('QUALIFICATION_RESOURCE_ACCOUNTING_REQUIRES_LINUX')
    output.mkdir(mode=0o700, exist_ok=False)
    before = identities()
    requested_limits = limits()
    command = [sys.executable, '-I', '-B', str(Path(__file__).resolve()), '--worker', str(output)]
    save(output / 'STARTED.json', {
        'schema': 'hepta.protected-edit-budget.local-start.v1', 'launches': 1,
        'supervisor_argv': getattr(sys, 'orig_argv', sys.argv),
        'worker_command': command, 'cwd': str(ROOT), 'limits': requested_limits,
        'source_before': before, 'retry_policy': 'no automatic retry; preserve this directory'
    })
    started = time.monotonic()
    timed_out = False
    with (output / 'stdout.log').open('xb') as stdout, (output / 'stderr.log').open('xb') as stderr:
        process = subprocess.Popen(command, cwd=ROOT, stdout=stdout, stderr=stderr, start_new_session=True)
        try:
            exit_code = process.wait(timeout=WORKER_WALL_SECONDS)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            exit_code = process.wait()
        stdout.flush()
        stderr.flush()
        os.fsync(stdout.fileno())
        os.fsync(stderr.fileno())
    elapsed = time.monotonic() - started
    after_error = None
    try:
        after = identities()
    except Exception as exc:
        after, after_error = None, type(exc).__name__ + ':' + str(exc)
    tests_path = output / 'tests.json'
    tests = json.loads(tests_path.read_text()) if tests_path.exists() else None
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    passed = exit_code == 0 and not timed_out and after == before and tests is not None and tests['passed']
    artifacts = []
    for name in ('STARTED.json', 'stdout.log', 'stderr.log', 'test_log.txt', 'tests.json'):
        path = output / name
        if path.exists():
            data = path.read_bytes()
            artifacts.append({'path': name, 'bytes': len(data), 'sha256': sha(data)})
    result = {
        'schema': 'hepta.protected-edit-budget.local-result.v1',
        'status': 'PASS_BOUNDED_EXACT_REFERENCE' if passed else 'FAIL_OR_BLOCKED_PRESERVED',
        'passed': passed, 'launches': 1, 'automatic_retry': False,
        'worker_exit_code': exit_code, 'timed_out': timed_out, 'worker_command': command,
        'wall_seconds_including_worker_startup': elapsed,
        'child_user_cpu_seconds': usage.ru_utime, 'child_system_cpu_seconds': usage.ru_stime,
        'child_max_rss_bytes_linux': usage.ru_maxrss * 1024, 'limits': requested_limits,
        'source_before': before, 'source_after': after, 'source_after_error': after_error,
        'source_unchanged': after == before, 'tests_summary': None if tests is None else
            {k: tests[k] for k in ('tests', 'failures', 'errors', 'skips', 'reference_calls', 'outcome_counts',
                                   'maximum_recorded_rational_operations', 'maximum_recorded_work_bits')},
        'artifacts': artifacts, 'python': sys.version,
        'scientific_model_calls': 0, 'torch_calls': 0, 'training_steps': 0,
        'cloud_requests': 0, 'gpu_calls': 0, 'production_adoption_claimed': False
    }
    save(output / 'result.json', result)
    print(json.dumps({'status': result['status'], 'tests_summary': result['tests_summary'],
                      'result_path': str(output / 'result.json')}, sort_keys=True))
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--worker', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.worker is not None:
        limits()
        try:
            return worker(args.worker)
        except Exception:
            traceback.print_exc()
            return 2
    if args.output is None:
        parser.error('--output is required for the sole supervised run')
    return supervise(args.output.resolve())


if __name__ == '__main__':
    raise SystemExit(main())
