"""Separately approved tiny/data entries; all Python sources use checked bytes."""
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types
import unittest

KEYS = {'tiny': 'wsp-3b67-e6-terminal-hidden-tiny-v1-q1',
        'data': 'wsp-3b67-e6-saved-train-terminal-hidden-v1-q1'}


def boot_read(path, sha, cap):
    if path.resolve(strict=True) != path:
        raise ValueError('BOOT_CANONICAL_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
            raise ValueError('BOOT_SOURCE_EXTENT')
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError('BOOT_READ_CHANGED')
    if len(raw) > cap or hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError('BOOT_SOURCE_SHA')
    return raw


def read_cgroup(require, limits):
    text = Path('/proc/self/cgroup').read_text()
    group = [line.split(':', 2)[2] for line in text.splitlines() if line.startswith('0::')]
    require(len(group) == 1 and '..' not in Path(group[0]).parts, 'CGROUP_V2_IDENTITY')
    path = Path('/sys/fs/cgroup') / group[0].lstrip('/')
    memory_max = (path / 'memory.max').read_text().strip()
    cpu_max = (path / 'cpu.max').read_text().strip()
    quota, period = cpu_max.split()
    require(memory_max == str(limits['memory_max_bytes']) and quota != 'max'
            and int(quota) == int(period) and int(period) > 0, 'ACTUAL_ONE_CPU_MEMORY_CGROUP')
    return {'raw': text, 'memory_max': memory_max, 'cpu_max': cpu_max,
            'scope': 'This one supervised Python process cgroup; host and metadata-client overhead is outside this limit.'}


def required_tiny(guard, here, request, approval):
    gate = approval['tiny_qualification']
    result_raw = guard.checked_file(here / 'tiny_q1/RESULT.json', gate['result'])
    terminal_raw = guard.checked_file(here / 'TINY_TRUSTED_TERMINAL.json', gate['trusted_terminal'])
    result, terminal = json.loads(result_raw), json.loads(terminal_raw)
    guard.require(result['passed'] is True and result['test_methods'] == 12
        and result['failures'] == result['errors'] == 0 and result['fixture_counts_passed'] is True
        and result['source_after_complete'] is True and result['environment_after_complete'] is True
        and result['freeze'] == request['freeze'] and result['protocol'] == request['protocol']
        and result['operation_key'] == KEYS['tiny'] and result['actual_TRAIN_files_read'] == 0
        and terminal['job_id'] == gate['job_id'] and terminal['state'] == 'succeeded'
        and type(terminal['exit_code']) is int and terminal['exit_code'] == 0
        and terminal['output_complete'] is True and terminal['output_durable'] is True
        and terminal['terminal_publication_confirmed'] is True,
        'REQUIRED_SAME_SOURCE_TINY_AND_TRUSTED_TERMINAL')
    return {'result': guard.pin(result_raw), 'trusted_terminal': guard.pin(terminal_raw)}, result_raw, terminal_raw


def main():
    if len(sys.argv) != 5 or sys.argv[1] != '--run' or sys.argv[2] not in KEYS:
        raise ValueError('Approved --run tiny|data request-SHA approval-SHA required')
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise ValueError('ISOLATED_NO_SITE_NO_BYTECODE_REQUIRED')
    mode = sys.argv[2]
    here = Path(__file__).resolve().parent
    request_name = ('TINY' if mode == 'tiny' else 'DATA') + '_REQUEST.json'
    approval_name = 'ROOT_' + ('TINY' if mode == 'tiny' else 'DATA') + '_EXECUTION_APPROVAL.json'
    request_raw = boot_read(here / request_name, sys.argv[3], 16384)
    approval_raw = boot_read(here / approval_name, sys.argv[4], 65536)
    request, approval = json.loads(request_raw), json.loads(approval_raw)
    if not (request['mode'] == mode and request['operation_key'] == KEYS[mode]
            and approval['approved'] is True and approval['operation_key'] == KEYS[mode]
            and approval['request_sha256'] == sys.argv[3] and approval['freeze'] == request['freeze']):
        raise ValueError('SEPARATE_EXACT_ROOT_APPROVAL_REQUIRED')
    helper_raw = boot_read(here / 'evidence_io.py', request['helper']['sha256'], 1 << 20)
    if 'evidence_io' in sys.modules:
        raise ValueError('FRESH_HELPER_MODULE')
    guard = types.ModuleType('evidence_io'); guard.__file__ = str(here / 'evidence_io.py')
    sys.modules['evidence_io'] = guard
    exec(compile(helper_raw, guard.__file__, 'exec'), guard.__dict__)
    require, pin = guard.require, guard.pin
    require(pin(helper_raw) == request['helper'], 'BOOT_HELPER_PIN')
    freeze_raw = guard.checked_file(here / 'FREEZE.json', request['freeze'])
    protocol_raw = guard.checked_file(here / 'PROTOCOL.json', request['protocol'])
    freeze, protocol = json.loads(freeze_raw), json.loads(protocol_raw)
    require(protocol['state'] == 'PREPARED_NOT_EXECUTED' and str(here) == protocol['remote_root'], 'PREPARED_FIXED_ROOT')
    limits = protocol['resources'][mode]
    resource.setrlimit(resource.RLIMIT_AS, (limits['address_space_bytes'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limits['cpu_seconds']))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits['per_file_bytes'],) * 2)
    affinity = sorted(os.sched_getaffinity(0)); require(affinity, 'CPU_AFFINITY')
    os.sched_setaffinity(0, {affinity[0]})
    nice = os.getpriority(os.PRIO_PROCESS, 0)
    if nice < 19:
        os.nice(19 - nice)
    os.umask(0o077)
    sys.set_int_max_str_digits(100000)
    def expired(signum, _frame):
        if signum == signal.SIGXCPU:
            signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        raise TimeoutError('FIXED_TERMINAL_HIDDEN_DIAGNOSTIC_RESOURCE_LIMIT')
    signal.signal(signal.SIGALRM, expired); signal.signal(signal.SIGXCPU, expired)
    signal.alarm(limits['alarm_seconds'])
    output = here / (mode + '_q1'); output.mkdir(mode=0o700, exist_ok=False)
    artifacts = guard.Artifacts(output, limits['total_output_bytes'], limits['per_file_bytes'])
    start, cpu = time.monotonic(), time.process_time()
    counts, inputs, before = Counter(), {}, None
    np = original = env = contract = None
    tiny_gate_raw = None
    log = io.StringIO()
    result = {'schema': 'hepta.e6.train-terminal-hidden.result.v1', 'mode': mode, 'passed': False,
        'operation_key': KEYS[mode], 'request': pin(request_raw), 'freeze': request['freeze'],
        'protocol': request['protocol'], 'phase': 'preflight', 'decision': None, 'production_eligible': False,
        'actual_TRAIN_files_read': 0, 'TEST_reads': 0, 'model_forwards': 0, 'matrix_multiplications': 0,
        'new_hidden_evaluations': 0, 'new_PMF_or_flow_calls': 0, 'fit_or_solver_calls': 0,
        'parameter_writes': 0, 'Core_calls': 0, 'native_calls': 0, 'new_radius_choices': 0,
        'source_after_complete': False, 'environment_after_complete': False,
        'all_allowlisted_inputs_after_complete': False, 'machine_head_verified': False,
        'target_only_necessary_conditions': True, 'shared147_solution_verified': False}
    complete = False
    try:
        before, raw = guard.checked_tree(here, freeze, keep=True)
        require(pin(raw['evidence_io.py']) == request['helper'] and raw['PROTOCOL.json'] == protocol_raw,
                'HELPER_AND_PROTOCOL_FULL_FREEZE')
        require(raw['ENTRY.py'] == guard.checked_file(here / 'ENTRY.py', before['ENTRY.py']), 'ENTRY_SOURCE_PIN')
        artifacts.put_json('RUN_CLAIM.json', {'request': pin(request_raw), 'approval': pin(approval_raw),
            'freeze': pin(freeze_raw), 'protocol': pin(protocol_raw), 'mode': mode})
        artifacts.put_json('SOURCE_BEFORE.json', before)
        artifacts.put_json('CGROUP.json', read_cgroup(require, limits))
        contract = json.loads(raw['ENVIRONMENT_CONTRACT.private.json'])
        original_train = json.loads(raw['reference/ORIGINAL_TRAIN_RESULT.json'])
        require(contract['original_profile_source'] == pin(raw['reference/ORIGINAL_TRAIN_RESULT.json'])
            and guard.json_bytes(contract['original_numeric_profile']) == guard.json_bytes(original_train['numeric_profile']),
            'ORIGINAL_TRAIN_NUMERIC_PROFILE_SOURCE')
        if mode == 'data':
            gate, first, second = required_tiny(guard, here, request, approval)
            tiny_gate_raw = (first, second)
            artifacts.put_json('PRIOR_TINY_GATE.json', gate)
        for name in ('geometry', 'cache_reader', 'scalar_decoder'):
            guard.load_checked_module(name, raw[name + '.py'], here / (name + '.py'))
        env = guard.load_checked_module('diagnostic_environment', raw['environment.py'], here / 'environment.py')
        np, original, observed = env.open_numpy(guard, here, raw, contract, counts)
        artifacts.put_json('NUMERIC_ENVIRONMENT_BEFORE.private.json', observed)
        result['phase'] = 'tiny_fixtures' if mode == 'tiny' else 'saved_cache_diagnostic'
        if mode == 'tiny':
            tests = guard.load_checked_module('terminal_hidden_tiny_tests', raw['test_tiny.py'], here / 'test_tiny.py')
            tests.NP, tests.RAW, tests.COUNTS = np, raw, counts
            expected = json.loads(raw['EXPECTED_TINY_COUNTS.json'])
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests.TinyFixtures)
            observed_tests = unittest.TextTestRunner(stream=log, verbosity=2, failfast=True).run(suite)
            artifacts.put_json('TINY_API_COUNTS.json', tests.API)
            artifacts.put_json('TINY_SCALAR_OBSERVATIONS.private.json', tests.OBSERVATIONS)
            result.update(test_methods=observed_tests.testsRun, failures=len(observed_tests.failures), errors=len(observed_tests.errors))
            require(observed_tests.wasSuccessful() and observed_tests.testsRun == expected['test_methods'], 'TINY_TEST_METHODS')
            require(dict(tests.API) == expected['explicit_API_counts'], 'PREDECLARED_TINY_TOP_LEVEL_COUNTS')
            require({k: counts[k] for k in expected['scalar_counts']} == expected['scalar_counts'], 'EXACT_TINY_SCALAR_COUNTS')
            require(counts['scalar_source_AST_requests'] == 5 and counts['scalar_source_AST_returns'] == 3,
                    'EXACT_TINY_CAPSULE_COUNTS')
            result['fixture_counts_passed'] = True
        else:
            diagnostic = guard.load_checked_module('saved_terminal_hidden_diagnostic', raw['diagnose.py'], here / 'diagnose.py')
            summary = diagnostic.run(np, guard, raw, protocol, artifacts, counts, inputs)
            require(counts['worlds_completed'] == counts['npz_containers_opened'] == 128
                and counts['npy_members_decoded'] == 256 and counts['input_reads_before'] == 256
                and counts['scalar_source_AST_requests'] == counts['scalar_source_AST_returns'] == 1
                and counts['cached_physical_rows_in_headers'] == 57635
                and 128 <= counts['physical_rows_selected'] <= 1386
                and all(counts[k] == counts['physical_rows_selected'] for k in
                        ('numpy_parent_row_views', 'scalar_sigmoid_calls', 'scalar_decode_returns',
                         'numpy_original_argmax_calls', 'numpy_terminal_argmax_calls'))
                and counts['ideal_Q_target_requests'] == 91 and counts['ideal_target_halfspaces'] <= 455,
                'FIXED_DATA_SCOPE_AND_WORK_COUNTS')
            artifacts.put_json('DIAGNOSTIC.private.json', summary)
            result['diagnostic'] = summary
        complete = True
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error))
        artifacts.put('FAILURE.txt', traceback.format_exc().encode())
    finally:
        signal.alarm(0)
        artifacts.put('UNITTEST.raw.txt', log.getvalue().encode())
        try:
            if env is not None and np is not None and original is not None:
                observed_after = env.after(guard, np, original, contract, counts)
                artifacts.put_json('NUMERIC_ENVIRONMENT_AFTER.private.json', observed_after)
                result['environment_after_complete'] = True
            after, _ = guard.checked_tree(here, freeze)
            require(after == before and guard.checked_file(here / 'FREEZE.json', request['freeze']) == freeze_raw
                and guard.checked_file(here / 'PROTOCOL.json', request['protocol']) == protocol_raw
                and boot_read(here / request_name, sys.argv[3], 16384) == request_raw
                and boot_read(here / approval_name, sys.argv[4], 65536) == approval_raw,
                'COMPLETE_SOURCE_REQUEST_APPROVAL_AFTER')
            artifacts.put_json('SOURCE_AFTER.json', after)
            result['source_after_complete'] = True
            if mode == 'data':
                checked = {}
                for path, identity in sorted(inputs.items()):
                    if Path(path).suffix == '.npz':
                        counts['train_npz_read_attempts_after'] += 1
                    value = guard.checked_file(Path(path), identity, 16 << 20)
                    if Path(path).suffix == '.npz':
                        counts['train_npz_file_reads_after'] += 1
                    checked[path] = pin(value)
                    counts['input_reads_after'] += 1; counts['input_bytes_after'] += len(value)
                artifacts.put_json('INPUT_IDENTITIES_BEFORE.private.json', inputs)
                artifacts.put_json('INPUT_IDENTITIES_AFTER.private.json', checked)
                require(checked == inputs, 'OPENED_INPUTS_AFTER')
                result['all_allowlisted_inputs_after_complete'] = len(inputs) == counts['input_reads_after'] == 256
                if tiny_gate_raw is not None:
                    _gate, first, second = required_tiny(guard, here, request, approval)
                    require((first, second) == tiny_gate_raw, 'PRIOR_TINY_GATE_AFTER')
            else:
                require(not inputs, 'NO_TINY_DATA_READS')
                result['all_allowlisted_inputs_after_complete'] = True
            require(not any(n == 'torch' or n.startswith('torch.') for n in sys.modules), 'NO_TORCH_AFTER')
        except BaseException as error:
            result['after_error'] = {'type': type(error).__name__, 'message': str(error)}
        result['actual_TRAIN_files_read'] = counts['train_npz_file_reads_before'] + counts['train_npz_file_reads_after']
        result['actual_TRAIN_npz_read_attempts'] = counts['train_npz_read_attempts_before'] + counts['train_npz_read_attempts_after']
        result['TRAIN_read_count_scope'] = 'Verified completed raw NPZ reads, including after checks; attempts are separate. Only two NPY members per before-read are decoded.'
        result['counts'] = dict(counts)
        result.update(cpu_before_finalization_seconds=time.process_time() - cpu,
            wall_before_finalization_seconds=time.monotonic() - start,
            maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            alarm_cancelled_for_finalization=True, finalization_covered_only_by_original_outer_timeout=True,
            actual_affinity=sorted(os.sched_getaffinity(0)), original_affinity=affinity,
            nice=os.getpriority(os.PRIO_PROCESS, 0),
            process_limits={'AS': resource.getrlimit(resource.RLIMIT_AS), 'CPU': resource.getrlimit(resource.RLIMIT_CPU)})
        result['passed'] = bool(complete and result['source_after_complete'] and result['environment_after_complete']
            and result['all_allowlisted_inputs_after_complete'] and 'after_error' not in result)
        result['phase'] = 'COMPLETED_READONLY_NECESSARY_DIAGNOSTIC' if result['passed'] else 'NOT_COMPLETED'
        observed_files = artifacts.finish()
        result_raw = guard.json_bytes(result)
        manifest_raw = guard.json_bytes({'files': observed_files})
        require(sum(v['bytes'] for v in observed_files.values()) + len(result_raw) + len(manifest_raw)
                <= limits['total_output_bytes'], 'FINAL_OUTPUT_TOTAL_CAP')
        for name, data in (('RESULT.json', result_raw), ('MANIFEST.json', manifest_raw)):
            with (output / name).open('xb') as stream:
                stream.write(data); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({'passed': result['passed'], 'phase': result['phase'], 'result': pin(result_raw)}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
