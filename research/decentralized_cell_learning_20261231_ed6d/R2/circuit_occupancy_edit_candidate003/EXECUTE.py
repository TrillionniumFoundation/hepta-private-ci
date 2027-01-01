"""One bounded original execution, with independent process-final acceptance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    if len(data) > 1024 * 1024:
        raise RuntimeError('outer receipt exceeds1MiB')
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def inventory(source, expected):
    actual = {}
    for name in expected:
        if '/' in name or '\\' in name or not name:
            raise RuntimeError('invalid fixed source filename')
        path = source / name
        if path.is_symlink() or not path.is_file():
            raise RuntimeError('nonregular fixed source')
        data = path.read_bytes()
        actual[name] = {'bytes': len(data), 'sha256': digest(data)}
    return actual


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))


def child_usage():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {'user_seconds': value.ru_utime, 'system_seconds': value.ru_stime,
            'peak_rss_raw': value.ru_maxrss,
            'peak_rss_unit': 'bytes' if sys.platform == 'darwin' else 'KiB'}


def stop_owned(process):
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        process.wait(timeout=5)
        return
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    output = Path(args.output).resolve()
    if output == source or source in output.parents or output in source.parents:
        raise RuntimeError('output and frozen source must be disjoint')
    output.mkdir(parents=False, exist_ok=False)
    record = {'schema': 'occupancy-original-process-receipt-v1', 'accepted': False,
              'scientific_process_launches': 0, 'automatic_retries': 0,
              'production_adoption': False, 'model_calls': 0, 'native_runs': 0,
              'run_owner': '/root', 'started_utc_epoch_ns': time.time_ns()}
    process = None
    before_child = child_usage()
    start = time.monotonic_ns()
    try:
        if sys.platform != 'linux' or sys.flags.isolated != 1:
            raise RuntimeError('reviewed Linux isolated Python outer profile required')
        free = shutil.disk_usage(output).free
        record['disk_entry_free_bytes'] = free
        if free < 64 * 1024 * 1024:
            raise RuntimeError('64MiB free required for bounded outputs and reserve')
        plan_data = (source / 'EXECUTION_PLAN.json').read_bytes()
        if len(plan_data) > 32768 or digest(plan_data) != args.plan_sha256:
            raise RuntimeError('exact externally pinned execution plan required')
        plan = json.loads(plan_data)
        if plan.get('schema') != 'occupancy-single-execution-plan-v1' or plan.get('maximum_launches') != 1:
            raise RuntimeError('invalid single-execution plan')
        expected = plan['source_files']
        wanted = {'rational_work.py', 'occupancy_solver.py', 'analytic_reference.py',
                  'run_study.py', 'PROTOCOL.json', 'THEORY_ZH.md', 'CHILD.py', 'EXECUTE.py', 'PINS.json'}
        if set(expected) != wanted:
            raise RuntimeError('complete original source plan required')
        observed = inventory(source, expected)
        if observed != expected:
            raise RuntimeError('original source bytes differ from frozen plan')
        record['plan_sha256'] = digest(plan_data)
        record['source_before'] = observed
        write_json(output / 'INTENT.json', {**record, 'source': str(source),
                   'original_hard_limits': {'CPU': [20, 25], 'AS': [536870912, 536870912],
                                            'FSIZE': [4194304, 4194304]},
                   'outer_wall_seconds': 30, 'final_child_wall_acceptance_seconds': 20,
                   'maximum_declared_science_json_bytes': 16777216,
                   'one_fresh_process_only': True})
        command = [sys.executable, '-I', '-B', str(source / 'CHILD.py'),
                   '--audit', str(output / 'API_GUARD.json'),
                   '--output', str(output / 'science'), '--pins', str(source / 'PINS.json')]
        record['command'] = command
        before_child = child_usage()
        child_start = time.monotonic_ns()
        stop_reason = None
        with (output / 'stdout.log').open('xb') as stdout, (output / 'stderr.log').open('xb') as stderr:
            process = subprocess.Popen(command, cwd=str(output), stdin=subprocess.DEVNULL,
                                       stdout=stdout, stderr=stderr, start_new_session=True,
                                       preexec_fn=child_limits, close_fds=True,
                                       env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8'})
            record['scientific_process_launches'] = 1
            record['pid'] = process.pid
            write_json(output / 'LAUNCH.json', {'pid': process.pid, 'command': command,
                       'utc_epoch_ns': time.time_ns(), 'monotonic_ns': child_start,
                       'retry_permitted': False})
            while process.poll() is None:
                if time.monotonic_ns() - child_start >= 30_000_000_000:
                    stop_reason = 'outer_wall_deadline'
                elif shutil.disk_usage(output).free < 16 * 1024 * 1024:
                    stop_reason = 'outer_disk_floor'
                if stop_reason:
                    stop_owned(process)
                    break
                time.sleep(0.02)
        child_wall = time.monotonic_ns() - child_start
        record.update(exit_code=process.returncode, stop_reason=stop_reason,
                      child_wall_nanoseconds=child_wall,
                      child_usage_before=before_child, child_usage_after=child_usage(),
                      source_after=inventory(source, expected))
        record['source_unchanged'] = record['source_after'] == expected
        record['stdout'] = {'bytes': (output / 'stdout.log').stat().st_size,
                            'sha256': digest((output / 'stdout.log').read_bytes())}
        record['stderr'] = {'bytes': (output / 'stderr.log').stat().st_size,
                            'sha256': digest((output / 'stderr.log').read_bytes())}
        if process.returncode != 0 or stop_reason:
            raise RuntimeError('original scientific process did not terminate successfully')
        if child_wall > 20_000_000_000 or not record['source_unchanged']:
            raise RuntimeError('final whole-process time or source qualification failed')
        receipt_path = output / 'science' / 'EXECUTION_RECEIPT.json'
        receipt_data = receipt_path.read_bytes()
        receipt = json.loads(receipt_data)
        result_path = output / 'science' / 'RESULTS.json'
        result_data = result_path.read_bytes()
        result = json.loads(result_data)
        guard = json.loads((output / 'API_GUARD.json').read_bytes())
        if receipt.get('complete') is not True or receipt.get('phase') != 'completed':
            raise RuntimeError('original driver receipt is incomplete')
        if result.get('status') != 'computed_pending_final_receipt' or result.get('primary_records') != 31 or result.get('reference_records') != 31:
            raise RuntimeError('incomplete original result roster')
        if result.get('checks') != result.get('passed_checks') or guard.get('blocked_api_attempts') != {}:
            raise RuntimeError('original result or Python API guard failed')
        if receipt.get('source_before') != receipt.get('source_after'):
            raise RuntimeError('driver source identities differ')
        for item in receipt['original_files_before_this_receipt']:
            path = output / 'science' / item['path']
            data = path.read_bytes()
            if len(data) != item['bytes'] or digest(data) != item['sha256']:
                raise RuntimeError('retained original does not match driver manifest')
        record['driver_receipt'] = {'bytes': len(receipt_data), 'sha256': digest(receipt_data)}
        record['results'] = {'bytes': len(result_data), 'sha256': digest(result_data),
                             'checks': result['checks'], 'primary_records': result['primary_records'],
                             'reference_records': result['reference_records']}
        record['accepted'] = True
    except BaseException as error:
        record['error'] = {'type': type(error).__name__, 'message': str(error),
                           'traceback': ''.join(traceback.format_exception(type(error), error, error.__traceback__))}
        if process is not None:
            try:
                stop_owned(process)
            except Exception as cleanup_error:
                record['owned_process_cleanup_error'] = repr(cleanup_error)
            record['last_process_returncode'] = process.returncode
            record['termination_confirmed'] = process.returncode is not None
        record['accepted'] = False
    finally:
        record['outer_wall_nanoseconds'] = time.monotonic_ns() - start
        record['outer_usage_scope'] = 'fresh wrapper and one owned child; child rusage covers its process, not request-level attribution'
        record['receipt_wall_scope'] = 'outer entry through receipt preparation; excludes this final receipt write'
        write_json(output / 'PROCESS_RECEIPT.json', record)
        print(json.dumps({k: record.get(k) for k in ('accepted', 'scientific_process_launches', 'exit_code', 'stop_reason', 'error', 'results')}))
    return 0 if record['accepted'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
