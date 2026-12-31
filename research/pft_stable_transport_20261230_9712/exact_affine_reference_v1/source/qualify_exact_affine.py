"""One owned, bounded synthetic child. Preparation is not execution authority."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
FILES = ('affine_contract.py', 'affine_linear.py', 'affine_lift.py',
         'affine_qualification_support.py', 'test_exact_affine.py',
         'qualify_exact_affine.py', 'wire_process_cleanup_v2.py',
         'CORE_API_V1_ZH.md', 'QUALIFICATION_PROTOCOL_V1_ZH.md')
CLEANUP_SHA = '68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2'
READ_TOTAL_CAP = 1048576
SOURCE_FILE_CAP = 65536
SOURCE_TOTAL_CAP = 196608
CONTROL_CAP, LOG_CAP, RECEIPT_CAP = 262144, 65536, 131072
WALL_SECONDS = 30.0


def need(condition, label):
    if not condition:
        raise ValueError(label)


def error_record(stage, error):
    return {'stage': stage, 'type': type(error).__name__, 'message': str(error)[:2048]}


class Reader:
    def __init__(self):
        self.reads_attempted = self.reads_completed = self.bytes_read = 0

    def read(self, path, cap):
        need(not path.is_symlink() and path.is_file(), 'regular input file required')
        remaining = READ_TOTAL_CAP - self.bytes_read
        need(remaining > 0, 'total read cap exhausted')
        allowed = min(cap + 1, remaining)
        self.reads_attempted += 1
        with path.open('rb') as handle:
            raw = handle.read(allowed)
            self.bytes_read += len(raw)
        need(len(raw) <= cap and len(raw) < remaining, 'read byte cap exceeded')
        self.reads_completed += 1
        return raw

    def snapshot(self):
        return {'attempted': self.reads_attempted, 'completed': self.reads_completed,
                'actual_bytes_read': self.bytes_read, 'total_cap': READ_TOTAL_CAP}


def identity(raw):
    return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def inventory(reader, expected):
    records, sources = {}, {}
    for name in FILES:
        raw = reader.read(BASE / name, SOURCE_FILE_CAP)
        records[name] = identity(raw)
        need(records[name] == expected[name], 'source identity: ' + name)
        sources[name] = raw
    need(sum(x['bytes'] for x in records.values()) <= SOURCE_TOTAL_CAP, 'source total cap')
    return records, sources


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (524288, 524288))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    need(hasattr(os, 'sched_getaffinity') and hasattr(os, 'sched_setaffinity'),
         'CPU affinity unsupported')
    allowed = os.sched_getaffinity(0)
    need(bool(allowed), 'empty CPU affinity')
    os.sched_setaffinity(0, {min(allowed)})


def child_once(out, cleanup_scope, receipt):
    process = None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    wall0 = time.monotonic()
    receipt.update(child_start_attempted=0, child_started=0, child_terminal_received=False,
                   child_exit_code=None, terminal_unknown=False, wall_budget_exhausted=False,
                   log_budget_exhausted=False, main_wait4_attempted=0, main_wait4_returned=0)
    try:
        with (out / 'child.stdout').open('xb') as stdout, (out / 'child.stderr').open('xb') as stderr:
            receipt['child_start_attempted'] = 1
            process = subprocess.Popen(
                [sys.executable, '-I', '-B', str(BASE / 'test_exact_affine.py'),
                 '--out', str(out / 'CONTROLS.json')], cwd=str(BASE),
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                start_new_session=True, preexec_fn=limits,
                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C',
                     'PYTHONHASHSEED': '0', 'PYTHONDONTWRITEBYTECODE': '1'})
            receipt['child_started'] = 1
            receipt['owned_child_pid'] = process.pid
            for unused in range(1600):
                if time.monotonic() - wall0 >= WALL_SECONDS:
                    receipt['wall_budget_exhausted'] = True
                    break
                receipt['main_wait4_attempted'] += 1
                waited = os.wait4(process.pid, os.WNOHANG)
                receipt['main_wait4_returned'] += 1
                known = cleanup_scope['observe_terminal'](process, receipt, waited, 'main_poll')
                if time.monotonic() - wall0 >= WALL_SECONDS:
                    receipt['wall_budget_exhausted'] = True
                if any((out / name).stat().st_size > LOG_CAP
                       for name in ('child.stdout', 'child.stderr')):
                    receipt['log_budget_exhausted'] = True
                if known or receipt['wall_budget_exhausted'] or receipt['log_budget_exhausted']:
                    break
                time.sleep(0.02)
            else:
                receipt['errors'].append({'stage': 'wait', 'message': 'main poll cap exhausted'})
    except BaseException as error:
        receipt['errors'].append(error_record('owned_child', error))
    finally:
        try:
            cleanup_scope['cleanup_child'](process, receipt)
        except BaseException as error:
            receipt['errors'].append(error_record('cleanup', error))
            receipt['terminal_unknown'] = process is not None and not receipt.get('child_terminal_received')
        try:
            cleanup_scope['finalize_cost'](process, receipt, before,
                                          resource.getrusage(resource.RUSAGE_CHILDREN),
                                          time.monotonic() - wall0)
        except BaseException as error:
            receipt['errors'].append(error_record('cost', error))
            receipt.update(complete_child_cost_available=False,
                           whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None)
        # A failed Popen attempt without a handle does not prove zero execution.
        if process is None:
            attempted = bool(receipt.get('child_start_attempted'))
            receipt.update(spawn_without_returned_handle_unknown=attempted,
                           terminal_unknown=attempted,
                           partial_child_work_may_be_unknown=attempted,
                           cleanup_completed=not attempted,
                           complete_child_cost_available=not attempted,
                           whole_child_tree_cpu_seconds=None if attempted else 0.0,
                           waited_process_peak_rss_kib=None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze', required=True)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    need(not out.exists(), 'create-only output directory already exists')
    out.mkdir(parents=True, exist_ok=False)
    reader = Reader()
    parent_wall, parent_cpu = time.monotonic(), time.process_time()
    receipt = {'schema': 'pft.exact-affine.qualification-operator.v1', 'status': 'entered',
               'errors': [], 'child_start_attempted': 0, 'child_started': 0,
               'qualification_attempts_authorized': 1, 'real_parameter_reads': 0,
               'model_calls': 0, 'old_suite_runs': 0,
               'limits': {'cpu_soft_seconds': 10, 'cpu_hard_seconds': 12,
                          'address_space_bytes': 268435456, 'cpus': 1,
                          'wall_seconds': WALL_SECONDS, 'cleanup_seconds': 5,
                          'controls_bytes': CONTROL_CAP, 'each_log_bytes': LOG_CAP}}
    before = expected = None
    try:
        freeze_raw = reader.read(Path(args.freeze).resolve(), 32768)
        need(sha256(freeze_raw).hexdigest() == args.freeze_sha256, 'freeze SHA mismatch')
        freeze = json.loads(freeze_raw)
        need(type(freeze) is dict and freeze.get('schema') == 'pft.exact-affine.source-freeze.v1', 'freeze schema')
        expected = freeze['files']
        need(type(expected) is dict and set(expected) == set(FILES), 'freeze roster')
        need(all(type(x) is dict and set(x) == {'bytes', 'sha256'}
                 and type(x['bytes']) is int and 0 < x['bytes'] <= SOURCE_FILE_CAP
                 and type(x['sha256']) is str and len(x['sha256']) == 64
                 for x in expected.values()), 'freeze file shape')
        before, sources = inventory(reader, expected)
        receipt['source_before'] = before
        need(before['wire_process_cleanup_v2.py']['sha256'] == CLEANUP_SHA, 'cleanup hard pin')
        cleanup_scope = {'__name__': 'exact_affine_verified_cleanup'}
        exec(compile(sources['wire_process_cleanup_v2.py'],
                     str(BASE / 'wire_process_cleanup_v2.py'), 'exec'), cleanup_scope)
        receipt['freeze_identity'] = identity(freeze_raw)
        child_once(out, cleanup_scope, receipt)
    except BaseException as error:
        receipt['errors'].append(error_record('preflight_or_dispatch', error))
    if expected is not None:
        try:
            after, unused = inventory(reader, expected)
            receipt['source_after'] = after
            need(before == after, 'source pre/post mismatch')
        except BaseException as error:
            receipt['errors'].append(error_record('source_after', error))
    receipt['artifacts'] = {}
    controls = None
    for name, cap in (('CONTROLS.json', CONTROL_CAP), ('child.stdout', LOG_CAP),
                      ('child.stderr', LOG_CAP)):
        if not (out / name).exists():
            continue
        try:
            raw = reader.read(out / name, cap)
            receipt['artifacts'][name] = identity(raw)
            if name == 'CONTROLS.json':
                controls = json.loads(raw)
        except BaseException as error:
            receipt['errors'].append(error_record('artifact:' + name, error))
    try:
        need(type(controls) is dict and controls['schema'] == 'pft.exact-affine.qualification.v1'
             and controls['status'] == 'passed' and len(controls['groups']) == 12
             and all(x['status'] == 'passed' for x in controls['groups'])
             and controls['public_api_calls'] == 33 and controls['helper_fault_calls'] == 1
             and controls['api_calls'] == 34 and controls['returned'] == 10
             and controls['expected_rejections_observed'] == 24
             and len(controls['public_observations']) == 33
             and len(controls['helper_observations']) == 1
             and controls['counts_match'] is True
             and controls['production_constants_unchanged'] is True
             and controls['injected_baselines_are_excluded_from_actual_totals'] is True
             and controls['scope']['synthetic_only'] is True
             and controls['scope']['real_parameters_or_npz_read'] == 0
             and controls['scope']['model_calls'] == 0
             and controls['scope']['old_suite_runs'] == 0
             and controls['scope']['cloud_calls'] == 0
             and controls['scope']['full_128_44_3_numerical_instance_executed'] is False
             and controls['scope']['work_cap_control_is_internal_state_fault_injection'] is True,
             'controls result gate')
        receipt['controls_summary'] = {k: controls[k] for k in
                                       ('status', 'public_api_calls', 'helper_fault_calls', 'api_calls',
                                        'returned', 'expected_rejections_observed',
                                        'actual_major_operation_totals')}
        need(receipt.get('child_terminal_received') and receipt.get('child_exit_code') == 0
             and not receipt.get('wall_budget_exhausted') and not receipt.get('log_budget_exhausted')
             and receipt.get('complete_child_cost_available'), 'owned terminal/cost gate')
        need(not receipt['errors'], 'operator accumulated errors')
        receipt['status'] = 'passed'
    except BaseException as error:
        receipt['errors'].append(error_record('result_gate', error))
        receipt['status'] = 'failed'
    receipt['file_io'] = reader.snapshot()
    receipt['child_started_scope'] = 'returned Popen handles; no handle after an attempt is unknown execution'
    receipt['parent_cost_scope'] = ('through cleanup and source/artifact reads, before final JSON serialization/write; '
                                    'parent cleanup CPU is not child CPU')
    receipt['parent_cpu_seconds'] = time.process_time() - parent_cpu
    receipt['parent_wall_seconds'] = time.monotonic() - parent_wall
    raw = (json.dumps(receipt, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')
    need(len(raw) <= RECEIPT_CAP, 'receipt byte cap')
    try:
        with (out / 'QUALIFICATION_OPERATOR_RECEIPT.json').open('xb') as handle:
            handle.write(raw)
    except BaseException as error:
        receipt['status'] = 'failed'
        receipt['errors'].append(error_record('receipt_write', error))
        fallback = (json.dumps(receipt, sort_keys=True, separators=(',', ':'),
                               ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')
        need(len(fallback) <= RECEIPT_CAP, 'fallback byte cap')
        sys.stdout.buffer.write(fallback)
        sys.stdout.buffer.flush()
        return 1
    print(json.dumps({'status': receipt['status'], 'receipt': identity(raw)}, sort_keys=True))
    return 0 if receipt['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
