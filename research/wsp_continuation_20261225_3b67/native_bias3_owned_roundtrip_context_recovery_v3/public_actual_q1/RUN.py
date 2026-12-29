"""Prepared genuine owned forward/inverse entry. No candidate is supplied here."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import tempfile
import time
import traceback
import types

sys.dont_write_bytecode = True
OPERATION = 'wsp25-3b67-native-bias3-owned-context-recovery-v3-q1'
RESOURCES = {'CPU_seconds': [45, 65], 'address_space_bytes': 1073741824,
    'per_file_bytes': 8388608, 'total_output_bytes': 33554432,
    'alarm_seconds': 60, 'H_timeout_seconds': 75, 'H_memory_max_bytes': 536870912,
    'H_cpu_quota_percent': 100, 'H_nice': 19,
    'inherited_native_context_wall_ms': 10000,
    'inherited_native_context_memory_bytes': 268435456}
SOURCE_NAMES = {'RUN.py', 'owned_patch_route.py', 'restore_closed_service.py',
                'environment.py', 'candidate_provenance.py', 'FINAL_GATE.py', 'fresh_context.py'}
EVIDENCE_NAMES = {'BUILD_RECEIPT.json', 'EVALUATION.json', 'CORE_VERIFICATION.json',
    'ENCODING.json', 'QUALIFICATION_RESULT.json', 'QUALIFICATION_TERMINAL.json',
    'FINAL_GATE_RESULT.json', 'FINAL_GATE_TERMINAL.json', 'QUALIFICATION_PROTOCOL.json',
    'KERNEL_SOURCE.hia', 'THRESHOLD_SOURCE_RECEIPT.json', 'EVENT_SELECTION_RECEIPT.json',
    'RADIUS_RECEIPT.json', 'CANDIDATE_DERIVATION_RECEIPT.json', 'PACKET.bin',
    'PARENT4.bin', 'CANDIDATE4.bin', 'CONTEXT_ORIGINAL.json',
    'ADMISSION_WORKLOAD.json', 'ADMISSION_EXPECTED.json'}
CONTROL_NAMES = {'CONTRACT.json', 'SERVICE_RESTORE_METADATA.json',
                 'COORDINATOR_SYSTEM_DEPENDENCIES.json', 'FIRST_FAILED_RESULT.json',
    'FIRST_FAILED_COMPONENT.json', 'FIRST_FAILED_TERMINAL.json', 'FIRST_FAILED_DIAGNOSIS.json'}


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def checked(path, expected, maximum=8 << 20):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and
         stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_uid in (0, os.getuid()) and not before.st_mode & 0o022
         and 0 <= before.st_size <= maximum, 'ordinary input: ' + str(path))
    raw = path.read_bytes()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
                        s.st_mode, s.st_nlink)
    need(fields(before) == fields(path.lstat()) and pin(raw) == expected,
         'input byte identity: ' + str(path))
    return raw


def module(name, raw, source_path):
    need(name not in sys.modules, 'fresh exact module: ' + name)
    result = types.ModuleType(name)
    result.__file__ = str(source_path)
    sys.modules[name] = result
    exec(compile(raw, str(source_path), 'exec'), result.__dict__)
    return result


def snapshot(root):
    out = {}
    for path in sorted(root.rglob('*')):
        s = path.lstat()
        need(not stat.S_ISLNK(s.st_mode), 'output symlink refused')
        if stat.S_ISDIR(s.st_mode):
            continue
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= 8 << 20,
             'bounded ordinary output')
        out[str(path.relative_to(root))] = pin(path.read_bytes())
    return out


def set_limit(which, soft, hard):
    old = resource.getrlimit(which)
    need(old[1] == resource.RLIM_INFINITY or hard <= old[1], 'no raising inherited hard limit')
    need(old[0] == resource.RLIM_INFINITY or soft <= old[0], 'no raising inherited soft limit')
    resource.setrlimit(which, (soft, hard))


def main():
    parser = argparse.ArgumentParser()
    for name in ('protocol', 'protocol-sha256', 'approval', 'approval-sha256', 'approval-bytes'):
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site and not sys.flags.optimize,
         'fixed isolated no-site interpreter')
    here = Path(__file__).resolve().parent
    need(Path(args.protocol) == here / 'PROTOCOL.json' and
         Path(args.approval) == here / 'ROOT_SCIENTIFIC_ENTRY_APPROVAL.json', 'fixed controls')
    need(args.approval_bytes.isascii() and args.approval_bytes.isdecimal() and
         0 < int(args.approval_bytes) <= 65536, 'bounded approval bytes')
    protocol_raw = (here / 'PROTOCOL.json').read_bytes()
    need(len(protocol_raw) <= 1 << 20 and pin(protocol_raw)['sha256'] == args.protocol_sha256,
         'exact frozen protocol')
    p = json.loads(protocol_raw)
    need(p['schema'] == 'hepta.bias3-owned-roundtrip.entry-protocol.v1' and
         p['status'] == 'frozen_actual_candidate_bound_not_run' and
         p['operation_key'] == OPERATION and p['resources'] == RESOURCES,
         'actual candidate and finite reviewed resource contract')
    need(set(p['new_sources']) == SOURCE_NAMES and
         set(p['inputs']) == EVIDENCE_NAMES | CONTROL_NAMES, 'complete closed input sets')
    os.umask(0o077)
    set_limit(resource.RLIMIT_AS, 1 << 30, 1 << 30)
    set_limit(resource.RLIMIT_CPU, 45, 65)
    set_limit(resource.RLIMIT_FSIZE, 8 << 20, 8 << 20)
    start, cpu = time.monotonic(), time.process_time()
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    def expire(*_):
        raise TimeoutError('fixed owned roundtrip budget')
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, expire)
    signal.alarm(60)
    output = here / 'run_q1'
    output.mkdir(mode=0o700, exist_ok=False)
    result = {'schema': 'hepta.bias3-owned-roundtrip.result.v1', 'passed': False,
        'phase': 'preflight', 'operation_key': OPERATION, 'protocol': pin(protocol_raw),
        'owned_route_started': False, 'actual_native_entrypoint_count': 0,
        'decision': None, 'adoption_authority': None, 'quality_evaluated': False,
        'production_adoption': False, 'checkpoint_writes': 0,
        'new_model': 0, 'new_Core': 0, 'new_compile': 0, 'new_borrowed_native': 0,
        'fresh_admission_passed': False, 'new_oracle': 0,
        'new_PMF': 0, 'TEST_reads': 0, 'automatic_retry': False,
        'process_limits': {k: list(resource.getrlimit(v)) for k, v in
            [('AS', resource.RLIMIT_AS), ('CPU', resource.RLIMIT_CPU), ('FSIZE', resource.RLIMIT_FSIZE)]}}
    originals, sources = {}, {}
    service = environment = qualified = inventory = archive_raw = component_result = None
    old_tmpdir, old_tempdir = os.environ.get('TMPDIR'), tempfile.tempdir
    def write(name, value):
        raw = value if type(value) is bytes else canonical(value) + b'\n'
        need(Path(name).name == name and len(raw) <= 8 << 20, 'bounded fresh receipt')
        with (output / name).open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        return pin(raw)
    try:
        for name, expected in p['new_sources'].items():
            sources[name] = checked(here / name, expected)
        for name, expected in p['inputs'].items():
            originals[name] = checked(here / name, expected)
        approval_raw = checked(here / 'ROOT_SCIENTIFIC_ENTRY_APPROVAL.json',
            {'bytes': int(args.approval_bytes), 'sha256': args.approval_sha256}, 65536)
        approval = json.loads(approval_raw)
        need(approval['approved'] is True and approval['allowed_runs'] == 1
             and approval['operation_key'] == OPERATION and approval['protocol'] == pin(protocol_raw)
             and approval['runner'] == pin(sources['RUN.py'])
             and approval['candidate_contract'] == pin(originals['CONTRACT.json'])
             and approval['owned_native_attempts_maximum'] == 2
             and approval['fresh_context_admission_reviewed'] is True
             and approval['execution_counts'] == p['execution_counts']
             and approval['first_failure'] == p['first_failure']
             and approval['production_adoption'] is False, 'explicit one-time actual source approval')
        originals['ROOT_SCIENTIFIC_ENTRY_APPROVAL.json'] = approval_raw
        contract = json.loads(originals['CONTRACT.json'])
        need(contract['operation_key'] == OPERATION and contract['execution_authorized'] is False
             and contract['authorization_source'] == 'separate ROOT_SCIENTIFIC_ENTRY_APPROVAL.json'
             and contract['actual_candidate_provided'] is True,
             'actual bound candidate; source freeze never grants execution')
        evidence = {name: originals[name] for name in EVIDENCE_NAMES}
        route = module('bound_bias3_owned_route', sources['owned_patch_route.py'], here / 'owned_patch_route.py')
        route.bind_candidate(contract, evidence)
        provenance = module('bound_bias3_candidate_provenance', sources['candidate_provenance.py'],
                            here / 'candidate_provenance.py')
        source_receipt = provenance.verify(evidence, approval, p['candidate_provenance'])
        result['candidate_provenance'] = write('CANDIDATE_PROVENANCE.json', source_receipt)
        result['actual_candidate_provenance_passed'] = True
        qualified = json.loads(originals['QUALIFICATION_PROTOCOL.json'])
        need(qualified['context_budget']['max_native_wall_ms'] ==
             RESOURCES['inherited_native_context_wall_ms'] and
             qualified['context_budget']['max_memory_bytes'] ==
             str(RESOURCES['inherited_native_context_memory_bytes']),
             'actual patch context retained; no borrowed TRAIN-context limits')
        result['inherited_native_context'] = {
            'wall_ms_per_invoke': qualified['context_budget']['max_native_wall_ms'],
            'AS_bytes_per_child': int(qualified['context_budget']['max_memory_bytes']),
            'CPU_soft_and_hard_per_child': [10, 10],
            'original_context_edited': False,
            'fresh_context_is_required_before_owned_adoption': True}
        inventory = json.loads(originals['COORDINATOR_SYSTEM_DEPENDENCIES.json'])
        need(pin(originals['COORDINATOR_SYSTEM_DEPENDENCIES.json']) ==
             qualified['dependencies']['inventory_identity'], 'original dependency inventory')
        environment = module('bound_bias3_environment', sources['environment.py'], here / 'environment.py')
        before_environment = environment.verify(qualified, inventory, p['python_executable'])
        write('SOURCE_AND_ENVIRONMENT_BEFORE.json', before_environment)
        write('INPUT_PINS_BEFORE.json', {k: pin(v) for k, v in originals.items()})
        restore = module('bound_bias3_restore', sources['restore_closed_service.py'], here / 'restore_closed_service.py')
        archive_raw = checked(p['qualified_archive']['path'], p['qualified_archive']['pin'])
        fresh_context = module('bound_bias3_fresh_context', sources['fresh_context.py'], here / 'fresh_context.py')
        source_gate = fresh_context.bind_preparation(originals, archive_raw, contract)
        write('FRESH_CONTEXT_PREPARATION_GATE.json', source_gate)
        result['fresh_context_saved_inputs_passed'] = True
        restored = restore.restore(archive_raw, originals['SERVICE_RESTORE_METADATA.json'], output / 'service')
        write('SERVICE_INITIAL_MANIFEST.json', restored)
        result['phase'] = 'open_exact_qualified_service_copy'
        source = Path(qualified['hepta_source'])
        dependency_root = Path(qualified['dependencies']['root'])
        need(not any(n == 'hepta' or n.startswith('hepta.') for n in sys.modules), 'no prior Hepta import')
        sys.path[:0] = [str(source), str(dependency_root)]
        tmp = output / 'tmp'; tmp.mkdir(mode=0o700)
        os.environ['TMPDIR'], tempfile.tempdir = str(tmp), str(tmp)
        from hepta.hia_agent_service import HIAAgentService
        service = HIAAgentService(output / 'service', artifact_roots=(str(output),),
                                  core_step_profile=qualified['core_step_profile'])
        write('INSTALLATION_BEFORE.json', service.identities)
        result.update(phase='fresh_admission_then_owned_roundtrip', owned_route_started=True,
                      actual_native_entrypoint_count=None, new_Core=None,
                      new_compile=None, new_borrowed_native=None)
        component_result = route.run_bound_roundtrip(contract, evidence, service, output / 'component', fresh_context)
        result['component_result'] = pin((output / 'component/COMPONENT_RESULT.json').read_bytes())
        result['actual_native_entrypoint_count'] = component_result['actual_native_entrypoint_count']
        for field in ('new_Core', 'new_compile', 'new_borrowed_native', 'fresh_admission_passed'):
            result[field] = component_result[field]
        result['fresh_context_api_attempts'] = component_result.get('fresh_context_api_attempts')
        need(component_result['passed'] is True and component_result['cleanup_confirmed'] is True
             and component_result['complete32_restore_passed'] is True and
             component_result['owned_invoke_attempts'] == 2 and
             component_result['actual_native_entrypoint_count'] == 2
             and component_result['fresh_admission_passed'] is True
             and component_result['new_Core'] == 2 and component_result['new_compile'] == 2
             and component_result['new_borrowed_native'] == 2,
             'two genuine invocations and exact restored32 bytes')
        result['phase'] = 'close_database_and_verify_after'
    except BaseException as error:
        result['failure'] = {'type': type(error).__name__, 'message': str(error)[:8192],
                             'traceback': traceback.format_exc(limit=20)[-16384:]}
    finally:
        # Never close/release an owned lease here. The component closes only
        # after both confirmed calls and complete byte gates; UNKNOWN is retained.
        if service is not None:
            try:
                write('INSTALLATION_AFTER.json', service.identities)
                result['active_leases_after'] = service.store.db.execute(
                    'SELECT count(*) FROM leases WHERE active=1').fetchone()[0]
                service.store.close()
                result['database_closed_without_owner_cleanup'] = True
            except BaseException as error:
                result['store_close_error'] = {'type': type(error).__name__, 'message': str(error)}
        if old_tmpdir is None:
            os.environ.pop('TMPDIR', None)
        else:
            os.environ['TMPDIR'] = old_tmpdir
        tempfile.tempdir = old_tempdir
        try:
            for name, raw in sources.items():
                need(checked(here / name, pin(raw)) == raw, 'source after: ' + name)
            for name, raw in originals.items():
                need(checked(here / name, pin(raw)) == raw, 'input after: ' + name)
            need((here / 'PROTOCOL.json').read_bytes() == protocol_raw, 'protocol after')
            need(archive_raw is not None and environment is not None, 'complete preflight reached')
            need(checked(p['qualified_archive']['path'], p['qualified_archive']['pin']) == archive_raw,
                 'original closed archive unchanged')
            after_environment = environment.verify(qualified, inventory, p['python_executable'])
            need(after_environment == before_environment, 'complete source/runtime identity after')
            write('SOURCE_AND_ENVIRONMENT_AFTER.json', after_environment)
            write('INPUT_PINS_AFTER.json', {k: pin(v) for k, v in originals.items()})
            result['all_source_environment_and_inputs_after_match'] = True
        except BaseException as error:
            result['all_source_environment_and_inputs_after_match'] = False
            result['after_error'] = {'type': type(error).__name__, 'message': str(error)}
        signal.alarm(0)
        child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_seconds=time.monotonic()-start, coordinator_CPU_seconds=time.process_time()-cpu,
            finished_child_CPU_seconds=(child_after.ru_utime+child_after.ru_stime
                                         -child_before.ru_utime-child_before.ru_stime),
            coordinator_maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            final_closed_directory_gate_required=True)
        result['passed'] = (result['phase'] == 'close_database_and_verify_after'
            and result.get('all_source_environment_and_inputs_after_match') is True
            and result.get('active_leases_after') == 0 and 'failure' not in result
            and 'store_close_error' not in result)
        result['phase'] = 'complete' if result['passed'] else 'failed_or_incomplete'
        files = snapshot(output)
        manifest_raw = canonical(files) + b'\n'
        result['output_bytes_before_manifest_and_RESULT'] = sum(x['bytes'] for x in files.values())
        result_raw = canonical(result) + b'\n'
        need(result['output_bytes_before_manifest_and_RESULT'] + len(manifest_raw) + len(result_raw)
             <= RESOURCES['total_output_bytes'], 'total includes manifest and final RESULT')
        write('ARTIFACTS_BEFORE_RESULT.json', manifest_raw)
        write('RESULT.json', result_raw)
    print(canonical({'passed': result['passed'], 'result': pin((output / 'RESULT.json').read_bytes())}).decode())
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
