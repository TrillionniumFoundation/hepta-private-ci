"""One bounded invocation of eight real-metadata controls; explicit failure receipts."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

WALL_SECONDS = 45
BOOTSTRAP = '''import os,resource,runpy,sys
def lower(kind,soft,hard):
 a,b=resource.getrlimit(kind)
 cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
 hard=cap(b,hard);resource.setrlimit(kind,(min(cap(a,soft),hard),hard))
lower(resource.RLIMIT_CPU,30,35)
lower(resource.RLIMIT_AS,512<<20,512<<20)
lower(resource.RLIMIT_FSIZE,4<<20,4<<20)
lower(resource.RLIMIT_NOFILE,128,128)
lower(resource.RLIMIT_CORE,0,0)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.nice(0)<15:os.nice(15-os.nice(0))
sys.argv=sys.argv[1:]
sys.path.insert(0,os.path.dirname(os.path.realpath(sys.argv[0])))
runpy.run_path(sys.argv[0],run_name='__main__')
'''


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, record, stage, cap=2 << 20):
    counts = record.setdefault('file_io', {}).setdefault(stage,
        {'attempted': 0, 'completed': 0, 'bytes_read': 0})
    counts['attempted'] += 1
    with Path(path).open('rb') as stream:
        raw = stream.read(cap + 1)
    counts['bytes_read'] += len(raw)
    require(len(raw) <= cap, 'qualification_operator_read_cap')
    counts['completed'] += 1
    return raw


def snapshot(directory, roster, record, stage):
    result = {}
    for name, expected in roster.items():
        relative = Path(name)
        require(not relative.is_absolute() and '..' not in relative.parts, 'qualification_operator_path')
        result[name] = identity(read(directory / relative, record, stage))
        require(result[name] == expected, 'qualification_operator_source_identity')
    return result


def main(args):
    started, self_cpu = time.monotonic(), time.process_time()
    root = Path(__file__).resolve().parent
    production = Path(args.production).resolve()
    output = Path(args.out).resolve()
    record = {'schema': 'hepta.greedy-model.boundary-qualification-operator.v1', 'status': 'starting',
        'new_qualification_attempts': 0, 'automatic_retry': False, 'process_started': False,
        'child_terminal_received': False, 'child_exit_code': None, 'terminal_unknown': False,
        'errors': [], 'artifact_errors': [], 'source_before': {}, 'source_after': {},
        'real_model_or_fetch_or_cloud_calls': 0, 'old_suites_executed': 0,
        'wall_seconds': WALL_SECONDS, 'cleanup_seconds': 5, 'HOME_overridden': False}
    process, helper, freeze, created, controls = None, None, None, False, None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    try:
        output.mkdir(exist_ok=False); created = True
        raw = read(args.freeze, record, 'freeze', 65536)
        require(identity(raw)['sha256'] == args.freeze_sha256, 'qualification_operator_freeze_sha')
        record['freeze'] = identity(raw); freeze = json.loads(raw)
        record['source_before']['qualification'] = snapshot(root, freeze['qualification_files'], record, 'qualification_before')
        record['source_before']['production'] = snapshot(production, freeze['production_files'], record, 'production_before')
        helper_path = production / 'source/wire_process_cleanup_v2.py'
        require(identity(read(helper_path, record, 'helper', 65536)) == {'bytes': 5292,
            'sha256': '68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2'}, 'qualification_cleanup_helper_identity')
        spec = importlib.util.spec_from_file_location('boundary_original_cleanup', helper_path)
        helper = importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
        child_output = output / 'controls'
        with (output / 'STDOUT.private.txt').open('xb') as stdout, (output / 'STDERR.private.txt').open('xb') as stderr:
            record['new_qualification_attempts'] = 1
            process = subprocess.Popen([sys.executable, '-I', '-B', '-c', BOOTSTRAP,
                str(root / 'run_boundary_qualification.py'), '--production', str(production),
                '--out', str(child_output), '--freeze', str(Path(args.freeze).resolve()),
                '--freeze-sha256', args.freeze_sha256], cwd=root, stdout=stdout, stderr=stderr,
                env=os.environ.copy(), start_new_session=True)
            record['process_started'] = True
            while True:
                waited = os.wait4(process.pid, os.WNOHANG)
                if helper.observe_terminal(process, record, waited, 'normal_wait'):
                    break
                if time.monotonic() - started >= WALL_SECONDS:
                    raise TimeoutError('new_qualification_wall_limit')
                time.sleep(0.02)
    except BaseException as error:
        record['errors'].append({'type': type(error).__name__, 'reason': str(error) if isinstance(error, (ValueError, TimeoutError)) else 'see_private_log'})
    finally:
        if helper is not None:
            helper.cleanup_child(process, record)
            helper.finalize_cost(process, record, before, resource.getrusage(resource.RUSAGE_CHILDREN), time.monotonic() - started)
            if process is None:
                record['waited_process_peak_rss_kib'] = None
        else:
            record['cleanup_attempted'] = False
            record['complete_child_cost_available'] = process is None
        if created:
            inventory = {}
            for relative, cap in (('STDOUT.private.txt', 1 << 20), ('STDERR.private.txt', 1 << 20),
                                  ('controls/CONTROLS.private.json', 1 << 20)):
                try:
                    path = output / relative
                    if path.exists():
                        raw = read(path, record, 'artifact_inventory', cap)
                        inventory[relative] = identity(raw)
                        if relative.endswith('CONTROLS.private.json'):
                            controls = json.loads(raw)
                except BaseException as error:
                    record['artifact_errors'].append({'path': relative, 'type': type(error).__name__})
            record['artifacts'] = inventory
        try:
            if freeze is not None:
                record['source_after']['qualification'] = snapshot(root, freeze['qualification_files'], record, 'qualification_after')
                record['source_after']['production'] = snapshot(production, freeze['production_files'], record, 'production_after')
                record['source_unchanged'] = record['source_before'] == record['source_after']
            else:
                record['source_unchanged'] = False
        except BaseException as error:
            record['source_unchanged'] = False
            record['errors'].append({'type': type(error).__name__, 'stage': 'final_source_identity'})
        record['nested_terminal_or_cost_unknown'] = bool(record['process_started'] and
            (controls is None or controls.get('fixture_counts', {}).get('stub_bootstrap_nested_terminal_or_cost_unknown', False)))
        if record['nested_terminal_or_cost_unknown']:
            record['complete_child_tree_cost_available'] = False
            record['whole_child_tree_cpu_seconds'] = None
        else:
            record['complete_child_tree_cost_available'] = bool(record.get('child_terminal_received'))
        if controls is not None:
            record['qualification_summary'] = {k: controls[k] for k in ('status', 'attempted_groups',
                'passed_groups', 'assertions_attempted', 'assertions_completed', 'fixture_counts', 'parent_audit_counts')}
        passed = (record.get('child_terminal_received') and record.get('child_exit_code') == 0
            and not record['errors'] and not record['artifact_errors'] and record['source_unchanged']
            and controls is not None and controls.get('status') == 'passed'
            and controls.get('attempted_groups') == controls.get('passed_groups') == 8
            and not record['nested_terminal_or_cost_unknown'])
        record['status'] = 'completed_passed' if passed else 'failed_or_incomplete'
        record['operator_self_cost_before_receipt'] = {'wall_seconds': time.monotonic() - started,
            'cpu_seconds': time.process_time() - self_cpu,
            'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        record['cost_scope'] = 'Owned child wait4 remains an observation; missing nested result leaves full tree CPU unknown. Real metadata-prefix and static wiring checks do not qualify model loading.'
        raw = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
        try:
            require(created, 'qualification_output_directory_not_owned')
            with (output / 'OPERATOR.private.json').open('xb') as stream:
                stream.write(raw)
        except BaseException as error:
            record['status'] = 'failed_or_incomplete'; record['receipt_write_error'] = type(error).__name__
            raw = (json.dumps(record, sort_keys=True, allow_nan=False) + '\n').encode()
        print(raw.decode(), end='', flush=True)
    return 0 if record['status'] == 'completed_passed' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('production', 'out', 'freeze', 'freeze-sha256'):
        parser.add_argument('--' + name, required=True)
    raise SystemExit(main(parser.parse_args()))
