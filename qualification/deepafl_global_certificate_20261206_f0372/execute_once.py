"""POSIX bounded execution receipt for one owned offline Python child group."""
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
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_json(path, value):
    with path.open('xb') as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()+b'\n')
        stream.flush()
        os.fsync(stream.fileno())


def phase_state(path, observed_ns):
    state = {'active': None, 'last_finished': None, 'parsed_events': 0}
    if not path.exists():
        return state
    for line in path.read_bytes().splitlines():
        try:
            row = json.loads(line)
        except (ValueError, UnicodeDecodeError) as error:
            state['incomplete_or_invalid_record'] = str(error)
            break
        state['parsed_events'] += 1
        if row.get('event') == 'started':
            state['active'] = row
        elif row.get('event') == 'finished':
            state['last_finished'] = row
            if state['active'] is not None and state['active']['phase'] == row['phase']:
                state['active'] = None
    if state['active'] is not None:
        elapsed = observed_ns-state['active']['started_monotonic_ns']
        state['active_elapsed_wall_seconds_at_observation'] = elapsed/10**9 if elapsed >= 0 else None
        state['monotonic_order_valid'] = elapsed >= 0
    return state


def terminate_owned_child(process, grace, confirmation, events, reason):
    for kind, wait_limit in ((signal.SIGTERM, grace), (signal.SIGKILL, confirmation)):
        if process.poll() is not None:
            return
        delivered = True
        try:
            os.killpg(process.pid, kind)
        except ProcessLookupError:
            delivered = False
        events.append({'signal': kind.name, 'delivered': delivered, 'reason': reason})
        try:
            process.wait(timeout=wait_limit)
            return
        except subprocess.TimeoutExpired:
            pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    sync_directory(output.parent)
    start_wall = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    process, child_start, timed_out, termination_attempted = None, None, False, False
    result = {'status': 'not_started', 'exit_code': 1, 'signals': []}
    try:
        frozen = json.loads((HERE/'FREEZE.json').read_text())
        for path, expected in frozen['files'].items():
            if hashlib.sha256((ROOT/path).read_bytes()).hexdigest() != expected:
                raise ValueError('frozen file changed before child start: '+path)
        protocol = json.loads((HERE/'PROTOCOL.json').read_text())
        budget = protocol['execution']['outer_timeout_seconds']
        grace = protocol['execution']['termination_grace_seconds']
        confirmation = protocol['execution']['kill_confirmation_timeout_seconds']
        if budget != 120 or grace != 5 or confirmation != 5:
            raise ValueError('unexpected frozen execution budget')
        command = [sys.executable, '-u', str(HERE/'run.py'), '--output', str(output/'artifacts')]
        result.update({'command': command, 'cwd': str(HERE), 'deadline_seconds': budget,
                       'termination_grace_seconds': grace, 'kill_confirmation_timeout_seconds': confirmation})
        env = os.environ.copy()
        for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                    'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            env[key] = '1'
        with (output/'stdout.log').open('xb') as stdout, (output/'stderr.log').open('xb') as stderr:
            child_start = time.perf_counter()
            process = subprocess.Popen(command, cwd=HERE, env=env, stdout=stdout,
                                       stderr=stderr, start_new_session=True)
            result['owned_child_pid'] = process.pid
            try:
                process.wait(timeout=budget)
            except subprocess.TimeoutExpired:
                timed_out = True
                termination_attempted = True
                terminate_owned_child(process, grace, confirmation, result['signals'], 'deadline')
            result['child_wall_seconds_until_exit_or_last_observation'] = time.perf_counter()-child_start
            for stream in (stdout, stderr):
                stream.flush()
                os.fsync(stream.fileno())
        confirmed = process.poll() is not None
        result.update({'child_return_code': process.returncode, 'primary_child_exit_confirmed': confirmed,
            'status': 'timed_out' if timed_out and confirmed else 'timeout_termination_unconfirmed'
                      if timed_out else 'child_exited',
            'exit_code': 124 if timed_out else process.returncode if process.returncode >= 0 else 1})
    except Exception as error:
        result.update({'status': 'wrapper_failed', 'exit_code': 1, 'error': type(error).__name__,
                       'message': str(error), 'traceback': traceback.format_exc()})
    finally:
        if process is not None and process.poll() is None and not termination_attempted:
            termination_attempted = True
            try:
                terminate_owned_child(process, grace, confirmation, result['signals'], 'wrapper_exception_cleanup')
            except Exception as error:
                result['cleanup_error'] = {'type': type(error).__name__, 'message': str(error)}
        if process is not None:
            result['primary_child_exit_confirmed'] = process.poll() is not None
            result['child_return_code'] = process.returncode
    observed = time.monotonic_ns()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    if child_start is not None:
        result.setdefault('child_wall_seconds_until_exit_or_last_observation', time.perf_counter()-child_start)
    result.update({'wrapper_wall_seconds_before_receipt_write': time.perf_counter()-start_wall,
        'deadline_triggered': timed_out,
        'child_user_seconds': after.ru_utime-before.ru_utime,
        'child_system_seconds': after.ru_stime-before.ru_stime,
        'child_usage_complete': process is not None and process.returncode is not None,
        'children_ru_maxrss': after.ru_maxrss,
        'ru_maxrss_unit': 'KiB' if sys.platform.startswith('linux') else 'bytes' if sys.platform == 'darwin' else 'platform-defined',
        'phase_state_at_observation': phase_state(output/'artifacts/phases.jsonl', observed),
        'scope': 'One owned child group, no execution retry. Primary child exit is not a generic proof that its entire process group is empty; unconfirmed primary exit remains a blocker.'})
    write_json(output/'wrapper_execution.json', result)
    sync_directory(output)
    print(json.dumps(result), flush=True)
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
