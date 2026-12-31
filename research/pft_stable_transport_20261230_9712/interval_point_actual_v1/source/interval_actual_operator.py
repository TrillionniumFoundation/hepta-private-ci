"""Interval ideal-family operator; inherited process machinery unchanged."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

PROFILE = {'cpus': 1, 'threads': 1, 'address_space_bytes': 536870912,
           'file_bytes': 67108864, 'cpu_seconds': 120, 'wall_seconds': 180}
BOOTSTRAP = """import base64,io,json,sys
p=json.load(sys.stdin)
s=base64.b64decode(p['runner_source_base64'],validate=True)
sys.stdin=io.TextIOWrapper(io.BytesIO(json.dumps(p['request']).encode('utf-8')),encoding='utf-8')
sys.argv=[p['runner_path']]
exec(compile(s,p['runner_path'],'exec'),{'__name__':'__main__','__file__':p['runner_path']})
"""


def strict_json(data):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('duplicate JSON key')
            out[key] = value
        return out
    def constant(_):
        raise ValueError('nonfinite JSON constant')
    return json.loads(data, object_pairs_hook=pairs, parse_constant=constant)


def checked_bytes(path, spec, limit, receipt):
    receipt['bootstrap_file_reads_attempted'] += 1
    if type(spec.get('bytes')) is not int or not 0 <= spec['bytes'] <= limit:
        raise ValueError('invalid frozen byte count')
    with Path(path).open('rb') as handle:
        data = handle.read(spec['bytes'] + 1)
    receipt['bootstrap_bytes_read'] += len(data)
    if len(data) != spec['bytes'] or hashlib.sha256(data).hexdigest() != spec['sha256']:
        raise ValueError('frozen file identity mismatch')
    receipt['bootstrap_file_reads_completed'] += 1
    return data


def constrain():
    os.setsid()
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for kind, value in [(resource.RLIMIT_AS, PROFILE['address_space_bytes']),
                        (resource.RLIMIT_FSIZE, PROFILE['file_bytes']),
                        (resource.RLIMIT_CPU, PROFILE['cpu_seconds']), (resource.RLIMIT_CORE, 0)]:
        resource.setrlimit(kind, (value, value))


CLEANUP_SECONDS = 5


def cleanup_child(process, receipt, killpg=None):
    """Observe or terminate/reap this owned process; never claim science completion."""
    receipt.update(cleanup_attempted=process is not None, cleanup_completed=False,
        cleanup_poll_attempted=0, cleanup_poll_completed=0,
        cleanup_kill_attempted=0, cleanup_kill_sent=0,
        cleanup_wait_attempted=0, cleanup_wait_completed=0,
        cleanup_process_group_missing=False, child_terminal_confirmed=False,
        terminal_unknown=process is not None, cleanup_timeout_seconds=CLEANUP_SECONDS,
        cleanup_errors=[])
    if process is None:
        receipt['child_handle_available'] = False
        return
    receipt['child_handle_available'] = True
    killer = os.killpg if killpg is None else killpg
    observed = None
    try:
        receipt['cleanup_poll_attempted'] += 1
        observed = process.poll()
        receipt['cleanup_poll_completed'] += 1
    except BaseException as error:
        receipt['cleanup_errors'].append({'stage': 'poll', 'error_type': type(error).__name__})
    if observed is None:
        try:
            receipt['cleanup_kill_attempted'] += 1
            killer(process.pid, signal.SIGKILL)
            receipt['cleanup_kill_sent'] += 1
        except ProcessLookupError:
            receipt['cleanup_process_group_missing'] = True
        except BaseException as error:
            receipt['cleanup_errors'].append({'stage': 'kill', 'error_type': type(error).__name__})
    try:
        receipt['cleanup_wait_attempted'] += 1
        terminal = process.wait(timeout=CLEANUP_SECONDS)
        if type(terminal) is not int:
            raise RuntimeError('wait did not return a terminal exit code')
        receipt['cleanup_wait_completed'] += 1
        receipt.update(cleanup_completed=True, child_terminal_confirmed=True,
                       terminal_unknown=False, cleanup_exit_code=terminal,
                       hard_termination_confirmed=terminal == -signal.SIGKILL)
    except BaseException as error:
        receipt['cleanup_errors'].append({'stage': 'wait', 'error_type': type(error).__name__})
    if receipt['terminal_unknown'] or receipt['cleanup_kill_attempted']:
        receipt['partial_child_work_may_be_unknown'] = True



def collect_artifacts(output, receipt):
    receipt.update(artifacts={}, artifact_inventory_errors=[], artifact_absent=[],
                   artifact_reads_attempted=0, artifact_reads_completed=0, artifact_bytes_read=0)
    expected = set()
    if receipt.get('subprocess_started'):
        expected.update(('CHILD_STDOUT.txt', 'CHILD_STDERR.private.txt'))
    if receipt.get('child_status') is not None:
        expected.add('INTERVAL_RESULTS.public.json')
    if receipt.get('child_witness_declared'):
        expected.add('INTERVAL_WITNESS.private.json')
    for name in ('CHILD_STDOUT.txt', 'CHILD_STDERR.private.txt', 'INTERVAL_RESULTS.public.json', 'INTERVAL_WITNESS.private.json'):
        try:
            path = output / name
            if not path.exists():
                receipt['artifact_absent'].append(name)
                if name in expected:
                    raise FileNotFoundError('declared artifact absent')
                continue
            receipt['artifact_reads_attempted'] += 1
            if path.is_symlink():
                raise ValueError('artifact symlink refused')
            with path.open('rb') as handle:
                data = handle.read(PROFILE['file_bytes'] + 1)
            receipt['artifact_bytes_read'] += len(data)
            if len(data) > PROFILE['file_bytes']:
                raise ValueError('artifact byte cap exceeded')
            receipt['artifacts'][name] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
            receipt['artifact_reads_completed'] += 1
        except BaseException as error:
            receipt['artifact_inventory_errors'].append({'name': name, 'error_type': type(error).__name__})
            receipt['status'] = 'failed'
    receipt['artifact_inventory_completed'] = not receipt['artifact_inventory_errors']


def save_receipts(output, receipt):
    receipt['receipt_write_errors'] = []
    for name, public in (('OPERATOR_RECEIPT.private.json', False), ('OPERATOR_COST.public.json', True)):
        try:
            payload = {k: v for k, v in receipt.items() if k not in ('request_id', 'error')} if public else receipt
            (output / name).write_text(json.dumps(payload, sort_keys=True, indent=2) + '\n')
        except BaseException as error:
            receipt['receipt_write_errors'].append({'name': name, 'error_type': type(error).__name__})
            receipt['status'] = 'failed'
    if receipt['receipt_write_errors']:
        try:
            (output / 'OPERATOR_RECEIPT.private.json').write_text(json.dumps(receipt, sort_keys=True, indent=2) + '\n')
        except BaseException as error:
            receipt['receipt_write_errors'].append({'name': 'OPERATOR_RECEIPT.private.json', 'retry': True,
                                                    'error_type': type(error).__name__})


def main():
    payload = sys.stdin.buffer.read(65537)
    if len(payload) > 65536:
        raise ValueError('request byte cap exceeded')
    request = strict_json(payload)
    if type(request) is not dict or set(request) != {'request_id', 'protocol_path', 'protocol_bytes', 'protocol_sha256', 'output_directory'}:
        raise ValueError('request roster mismatch')
    output = Path(request['output_directory'])
    if not output.is_absolute():
        raise ValueError('absolute output directory required')
    output.mkdir(parents=True, exist_ok=False)
    start, usage0 = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {'schema': 'hepta.interval-point.actual-operator.v1', 'status': 'starting',
        'request_id': request['request_id'], 'request_sha256': hashlib.sha256(payload).hexdigest(),
        'profile': PROFILE, 'subprocess_attempted': 0, 'subprocess_started': 0, 'subprocess_completed': 0,
        'automatic_science_retry': False, 'operator_direct_NPZ_reads': 0, 'operator_model_forwards': 0,
        'operator_candidate_constructions': 0, 'bootstrap_file_reads_attempted': 0, 'bootstrap_file_reads_completed': 0,
        'bootstrap_bytes_read': 0}
    process = None
    try:
        raw = checked_bytes(request['protocol_path'], {'bytes': request['protocol_bytes'], 'sha256': request['protocol_sha256']}, 1048576, receipt)
        protocol = strict_json(raw)
        if protocol['request_id'] != request['request_id'] or protocol['profile'] != PROFILE:
            raise ValueError('protocol request/profile mismatch')
        runner = protocol['sources']['runner']
        source = checked_bytes(runner['path'], runner, 262144, receipt)
        receipt['runner_source_sha256'] = hashlib.sha256(source).hexdigest()
        child_payload = json.dumps({'runner_source_base64': base64.b64encode(source).decode('ascii'),
                                    'runner_path': runner['path'], 'request': request}).encode('utf-8')
        environment = {k: v for k, v in os.environ.items() if k in ('PATH', 'LANG', 'LC_ALL', 'TZ')}
        environment.update(PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0', OMP_NUM_THREADS='1',
                           OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
        receipt['subprocess_attempted'] += 1
        with (output / 'CHILD_STDOUT.txt').open('wb') as stdout, (output / 'CHILD_STDERR.private.txt').open('wb') as stderr:
            process = subprocess.Popen([sys.executable, '-B', '-c', BOOTSTRAP], stdin=subprocess.PIPE,
                stdout=stdout, stderr=stderr, env=environment, preexec_fn=constrain)
            receipt['subprocess_started'] += 1
            try:
                process.communicate(child_payload, timeout=PROFILE['wall_seconds'])
                receipt['subprocess_completed'] += 1
            except subprocess.TimeoutExpired:
                receipt.update(wall_timeout_observed=True, partial_child_work_may_be_unknown=True)
                raise TimeoutError('aggregate child wall limit exceeded')
        receipt['exit_code'] = process.returncode
        public = output / 'INTERVAL_RESULTS.public.json'
        if public.exists():
            result = strict_json(public.read_bytes())
            receipt['child_status'] = result['status']; receipt['child_counts'] = result['work']
            receipt['child_claim_valid'] = result.get('result_valid_for_claim') is True
            receipt['child_target_gap_met'] = result.get('output', {}).get('target_gap_met')
            receipt['child_witness_declared'] = type(result.get('private_witness')) is dict
        receipt['status'] = 'completed' if process.returncode == 0 and receipt.get('child_status') == 'bounded_all_feasible_kappa_ideal_family' and receipt.get('child_claim_valid') else 'failed'
    except BaseException as error:
        receipt.update(status='failed', error_type=type(error).__name__, error=str(error))
    finally:
        cleanup_child(process, receipt)
        if receipt['terminal_unknown']:
            receipt['status'] = 'failed'
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        observed_cost = {'cpu_user_seconds': usage.ru_utime - usage0.ru_utime,
                         'cpu_system_seconds': usage.ru_stime - usage0.ru_stime,
                         'peak_rss_kib': usage.ru_maxrss}
        receipt['whole_child_cost'] = {'wall_seconds': time.monotonic() - start,
            'cpu_user_seconds': None if receipt['terminal_unknown'] else observed_cost['cpu_user_seconds'],
            'cpu_system_seconds': None if receipt['terminal_unknown'] else observed_cost['cpu_system_seconds'],
            'peak_rss_kib': None if receipt['terminal_unknown'] else observed_cost['peak_rss_kib'],
            'complete_child_cost_available': not receipt['terminal_unknown'],
            'observed_reaped_child_usage': observed_cost,
            'scope': 'operator wall through bounded cleanup; unreconciled child CPU/RSS remain null; inner time is nested'}
        collect_artifacts(output, receipt)
        save_receipts(output, receipt)
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if receipt['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
