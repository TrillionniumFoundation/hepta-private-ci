"""EM original-shard merge: new actual kernel, sealed primary then one Fraction oracle."""
import argparse
import hashlib
import json
import os
import signal
from pathlib import Path
import sys
import time
import traceback
import types

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
MIB = 1024 * 1024

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_source(row):
    path = BASE / row['path']
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4 * MIB:
        raise ValueError('regular bounded frozen source required')
    data = path.read_bytes()
    if len(data) != row['bytes'] or sha(data) != row['sha256']:
        raise ValueError('source pin differs: ' + row['path'])
    return data

def load_module(name, row):
    if name in sys.modules:
        raise ValueError('preexisting scientific module: ' + name)
    data = read_source(row)
    module = types.ModuleType(name)
    module.__file__ = str(BASE / row['path'])
    sys.modules[name] = module
    exec(compile(data, module.__file__, 'exec'), module.__dict__)
    return module

def inventory(files):
    return {key: {'bytes': len(raw), 'sha256': sha(raw)}
            for key, row in files.items() for raw in (read_source(row),)}

def error_record(error):
    row = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
    if hasattr(error, 'report'):
        report = error.report
        try:
            json.dumps(report, allow_nan=False)
            row['original_report'] = report
        except (TypeError, ValueError):
            row['report_not_json'] = {'type': type(report).__name__, 'repr': repr(report)[:4096]}
    return row

def binary_identity(item):
    path = Path(item['path'])
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 16 * MIB:
        raise ValueError('fixed bounded runtime file required')
    raw = path.read_bytes()
    observed = {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}
    if observed != item:
        raise ValueError('runtime binary identity differs')
    return observed

def runtime_identity(plan):
    if os.uname().machine != 'x86_64' or sys.byteorder != 'little':
        raise ValueError('fixed Linux x86-64 little-endian host required')
    if str(Path(sys.executable).resolve()) != plan['runtime']['python']['path']:
        raise ValueError('executing Python differs from frozen new-host identity')
    return {'python': binary_identity(plan['runtime']['python']),
            'libraries': [binary_identity(row) for row in plan['runtime']['libraries']]}

def cgroup_snapshot(plan):
    line = next(row for row in Path('/proc/self/cgroup').read_text().splitlines() if row.startswith('0::'))
    relative = line[3:]
    if not relative.startswith('/') or '..' in relative.split('/'):
        raise ValueError('unexpected owned cgroup path')
    directory = Path('/sys/fs/cgroup') / relative.lstrip('/')
    values = {name: (directory / name).read_text().strip() for name in
              ('memory.max', 'memory.current', 'memory.peak', 'memory.events', 'cpu.max', 'cpu.stat', 'cgroup.events')}
    quota, period = map(int, values['cpu.max'].split())
    if (int(values['memory.max']) != plan['limits']['cgroup_memory_bytes']
            or quota <= 0 or period <= 0 or quota != period):
        raise ValueError('actual transient cgroup does not match frozen 512 MiB/one-CPU contract')
    return {'path': str(directory), 'values': values}

def signal_mask_snapshot():
    blocked = sorted(int(x) for x in signal.pthread_sigmask(signal.SIG_BLOCK, []))
    if any(int(x) in blocked for x in (signal.SIGALRM, signal.SIGTERM, signal.SIGINT, signal.SIGXCPU)):
        raise ValueError('required budget signal is blocked')
    return blocked


def build_binding(plan):
    build_plan_raw = read_source(plan['files']['build_plan'])
    build_plan = json.loads(build_plan_raw)
    build = json.loads(read_source(plan['files']['build_result']))
    terminal = json.loads(read_source(plan['files']['build_terminal']))
    if (terminal['job_id'] != plan['build_job_id'] or terminal['state'] != 'succeeded'
            or terminal['exit_code'] != 0 or terminal['output_complete'] is not True
            or build['status'] != 'SUCCEEDED_NEW_HOST_BUILD_LINK_ONLY'
            or build['plan_sha256'] != sha(build_plan_raw)
            or build['source_before'] != build['source_after']
            or build['source_before']['all_exact'] is not True
            or build['source_before']['files'] != 335
            or build['source_before']['bytes'] != 5080659):
        raise ValueError('actual new-host build receipt binding differs')
    expected_shared = {key: plan['shared_artifact'][key] for key in ('bytes', 'sha256')}
    expected_checker = {key: plan['files']['checker'][key] for key in ('bytes', 'sha256')}
    expected_linker = {'path': build_plan['linker']['resolved'],
                       **{key: build_plan['linker'][key] for key in ('bytes', 'sha256')}}
    if (build['shared'] != expected_shared
            or build['shared_build']['output'] != plan['shared_artifact']['path']
            or build['shared_build']['artifact_sha256'] != expected_shared['sha256']
            or build_plan['driver'] != expected_checker
            or build['python_before'] != plan['runtime']['python']
            or build['python_before'] != build['python_after']
            or build['linker_before'] != expected_linker
            or build['linker_before'] != build['linker_after']
            or build['runtime_libraries_before'] != plan['runtime']['libraries']
            or build['runtime_libraries_before'] != build['runtime_libraries_after']
            or build_plan['compiler_directory'] != plan['compiler_root']
            or any(build[key] != 0 for key in ('vm_calls', 'native_calls', 'dataset_evaluations'))):
        raise ValueError('artifact/checker/Python is not the admitted new-host build')
    return build_plan


class Writer:
    def __init__(self, root):
        self.root, self.files, self.total = root, [], 0
        root.mkdir(exist_ok=False)

    def save(self, name, value):
        if '/' in name or '\\' in name or name in ('', '.', '..'):
            raise ValueError('leaf output name required')
        raw = (json.dumps(value, ensure_ascii=True, sort_keys=True, allow_nan=False) + '\n').encode()
        if len(raw) > 512 * 1024 or self.total + len(raw) > 4 * MIB:
            raise ValueError('frozen retained output budget exceeded')
        self.total += len(raw)
        with (self.root / name).open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        if (self.root / name).read_bytes() != raw:
            raise ValueError('original output readback differs')
        row = {'path': name, 'bytes': len(raw), 'sha256': sha(raw)}
        self.files.append(row)
        return row

    def verify_all(self):
        if sorted(p.name for p in self.root.iterdir()) != sorted(x['path'] for x in self.files):
            raise ValueError('output set differs from original ledger')
        for row in self.files:
            raw = (self.root / row['path']).read_bytes()
            if len(raw) != row['bytes'] or sha(raw) != row['sha256']:
                raise ValueError('saved original bytes changed')

def main():
    entered = time.monotonic_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan-sha256', required=True)
    args = parser.parse_args()
    plan_bytes = (ROOT / 'NATIVE_QUALIFICATION_PLAN_001.json').read_bytes()
    if sha(plan_bytes) != args.plan_sha256:
        raise ValueError('external frozen plan identity differs')
    plan = json.loads(plan_bytes)
    if plan['schema'] != 'hepta.hia.em-shard-merge.qualification-plan.v1':
        raise ValueError('frozen EM-shard qualification plan required')
    guard_module = load_module('_hia_qualification_guard', plan['files']['guard'])
    guard = guard_module.DirectGuard()
    writer = Writer(Path(plan['output']))
    result = {'schema': 'hepta.hia.em-shard-merge.qualification.v1', 'accepted': False,
              'execution_revision': '001-em-original-shards-q20-to-q16',
              'counts': {'input_materializers': 0, 'assemblies': 0, 'vm_calls': 0,
                         'native_numeric_calls': 0, 'native_abi_calls': 0,
                         'reference_entries': 0, 'reference_cases': 0,
                         'reference_decoded_words': 0, 'host_metadata_controls': 0},
              'production_adoption': False, 'pouw': False, 'E_step_calls': 0,
              'BP_calls': 0, 'model_body_forward_calls': 0, 'new_observations': 0,
              'automatic_retries': 0, 'plan_sha256': args.plan_sha256,
              'counter_semantics': 'Entry attempts; saved original outputs identify completed calls.',
              'external_exit_and_readback_required': True, 'guard_at_entry': guard.entry,
              'blocked_signals_at_entry': signal_mask_snapshot(),
              'source_quantization_is_conditional': True, 'E_step_and_staleness_errors_certified': False,
              'live_owner_provenance_verified': False}
    checker, build_plan = None, None
    phase = {'kind': 'preflight', 'index': None, 'id': None}
    writer.save('START.json', dict(result, started_unix_ns=time.time_ns(),
                source_files=plan['files'], output=plan['output'], one_roster=True))
    try:
        os.environ.clear()
        os.environ.update({'PATH': '/usr/bin:/bin', 'LC_ALL': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1'})
        result['source_before'] = inventory(plan['files'])
        result['runtime_before'] = runtime_identity(plan)
        result['cgroup_before'] = cgroup_snapshot(plan)
        build_plan = build_binding(plan)
        checker = load_module('_hia_qualification_source_checker', plan['files']['checker'])
        result['compiler_before'] = checker.source_check(Path(build_plan['root']), build_plan)
        writer.save('ADMISSION_BEFORE.json', {'runtime': result['runtime_before'],
                    'cgroup': result['cgroup_before'], 'compiler': result['compiler_before'],
                    'build_job_id': plan['build_job_id'], 'build_plan_sha256': sha(read_source(plan['files']['build_plan']))})
        document = json.loads(read_source(plan['files']['cases']))
        if (len(document['numeric_cases']) != 44 or len(document['abi_cases']) != 8
                or len(document['relations']) != 5):
            raise ValueError('exact fixed 44 numeric, 8 ABI and 5 relation roster required')
        inputs = load_module('inputs_only', plan['files']['inputs'])
        result['counts']['input_materializers'] += 1
        prepared = inputs.numeric_inputs(document)
        writer.save('ALL_INPUTS.json', {'raw': document, 'prepared': prepared})
        if any(name == 'hepta' or name.startswith('hepta.') for name in sys.modules):
            raise ValueError('HIA was loaded before the frozen compiler admission')
        sys.path.insert(0, plan['compiler_root'])
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import execute_program
        result['counts']['assemblies'] += 1
        program = assemble_program(read_source(plan['files']['assembly']), source_name='em_stats_merge_mstep.hepta')
        native = load_module('_hia_qualification_native', plan['files']['native'])
        phase = {'kind': 'library-load', 'index': None, 'id': None}
        writer.save('LIBRARY_LOAD_INTENT.json', {'artifact': plan['shared_artifact'],
                    'build_job_id': plan['build_job_id'], 'calls_HIA_entrypoint': False})
        library, function = native.load_library(plan['shared_artifact']['path'],
                    plan['shared_artifact']['sha256'], plan['shared_artifact']['bytes'])
        writer.save('LIBRARY_LOADED.json', {'artifact': plan['shared_artifact'], 'loaded': True})
        primary, abi_primary, primary_files = {}, {}, []
        for index, item in enumerate(prepared):
            suffix = str(index).zfill(3) + '.json'
            phase = {'kind': 'vm', 'index': index, 'id': item['id']}
            primary_files.append(writer.save('VM_INTENT_' + suffix, {
                'id': item['id'], 'input_i64': item['input_i64'], 'input_hex': item['input_hex'],
                'entry': 'em_stats_merge_mstep', 'max_steps': 4096, 'max_heap_bytes': 0, 'max_call_depth': 4}))
            result['counts']['vm_calls'] += 1
            vm_started_wall, vm_started_cpu = time.monotonic_ns(), time.process_time_ns()
            try:
                vm = execute_program(program, 'em_stats_merge_mstep', item['input_i64'],
                                     max_steps=4096, max_heap_bytes=0, max_call_depth=4)
            except BaseException as error:
                result['entry_failure'] = {'phase': phase, 'error': error_record(error),
                    'input_i64': item['input_i64'], 'input_hex': item['input_hex'],
                    'process_cpu_ns': time.process_time_ns() - vm_started_cpu,
                    'wall_ns': time.monotonic_ns() - vm_started_wall}
                writer.save('VM_ERROR_' + suffix, result['entry_failure'])
                raise
            vm_cpu_ns = time.process_time_ns() - vm_started_cpu
            vm_wall_ns = time.monotonic_ns() - vm_started_wall
            vm_row = {'id': item['id'], 'input_i64': item['input_i64'], 'input_hex': item['input_hex'],
                      'vm': vm, 'vm_wall_ns': vm_wall_ns, 'vm_process_cpu_ns': vm_cpu_ns}
            primary_files.append(writer.save('VM_RESULT_' + suffix, vm_row))
            phase = {'kind': 'native-numeric', 'index': index, 'id': item['id']}
            primary_files.append(writer.save('NATIVE_NUMERIC_INTENT_' + suffix, {
                'id': item['id'], 'input_i64': item['input_i64'], 'input_hex': item['input_hex'],
                'input_len': 288, 'output_len': 80, 'input_pointer': 'valid', 'output_pointer': 'valid',
                'vm_result': primary_files[-1], 'artifact_sha256': plan['shared_artifact']['sha256']}))
            result['counts']['native_numeric_calls'] += 1
            try:
                observed = native.native_call(function, item['input_i64'])
            except BaseException as error:
                result['entry_failure'] = {'phase': phase, 'error': error_record(error)}
                writer.save('NATIVE_NUMERIC_ERROR_' + suffix, result['entry_failure'])
                raise
            primary_files.append(writer.save('NATIVE_NUMERIC_RESULT_' + suffix, {'id': item['id'], 'native': observed}))
            row = dict(vm_row, native=observed)
            primary[item['id']] = row
            primary_files.append(writer.save('PRIMARY_NUMERIC_' + suffix, row))
        by_id = {item['id']: item for item in prepared}
        if plan['abi_base_numeric_case'] != 'N04':
            raise ValueError('frozen ABI source input differs')
        for index, case in enumerate(document['abi_cases']):
            suffix = str(index).zfill(3) + '.json'
            phase = {'kind': 'native-abi', 'index': index, 'id': case['id']}
            source_item = by_id[plan['abi_base_numeric_case']]
            arguments = {k: case[k] for k in ('input_len', 'output_len', 'input_pointer', 'output_pointer')}
            primary_files.append(writer.save('NATIVE_ABI_INTENT_' + suffix, {
                'id': case['id'], 'base_numeric_case': plan['abi_base_numeric_case'],
                'input_i64': source_item['input_i64'], 'input_hex': source_item['input_hex'],
                'arguments': arguments, 'artifact_sha256': plan['shared_artifact']['sha256']}))
            result['counts']['native_abi_calls'] += 1
            try:
                observed = native.native_call(function, source_item['input_i64'], **arguments)
            except BaseException as error:
                result['entry_failure'] = {'phase': phase, 'error': error_record(error)}
                writer.save('NATIVE_ABI_ERROR_' + suffix, result['entry_failure'])
                raise
            row = {'id': case['id'], 'native': observed}
            primary_files.append(writer.save('NATIVE_ABI_RESULT_' + suffix, row))
            abi_primary[case['id']] = row
            primary_files.append(writer.save('PRIMARY_ABI_' + suffix, row))
        writer.save('PRIMARY_SEAL.json', {'complete_numeric': 44, 'complete_abi': 8,
                    'files': primary_files, 'reference_modules_not_loaded': all(
                        name not in sys.modules for name in ('em_merge_fraction_reference',))})
        writer.verify_all()
        phase = {'kind': 'independent-reference', 'index': None, 'id': None}
        writer.save('REFERENCE_INTENT.json', {
            'entry': 'run_frozen_reference', 'entry_attempt': 1,
            'reference_source': plan['files']['reference'],
            'input_source': plan['files']['cases'], 'all_primary_sealed': True})
        oracle = load_module('em_merge_fraction_reference', plan['files']['reference'])
        result['counts']['reference_entries'] += 1
        reference_report = oracle.run_frozen_reference(read_source(plan['files']['cases']))
        writer.save('REFERENCE_ALL.json', reference_report)
        result['counts']['reference_cases'] = reference_report['actual_work']['numeric_entries']
        result['counts']['reference_decoded_words'] = reference_report['actual_work']['decoded_words']
        if (reference_report.get('accepted') is not True
                or result['counts']['reference_cases'] != 44
                or result['counts']['reference_decoded_words'] != 1584
                or len(reference_report['numeric_cases']) != 44
                or len(reference_report['relations']) != 5):
            raise ValueError('independent reference did not complete the fixed roster')
        references = {}
        for index, reference in enumerate(reference_report['numeric_cases']):
            if reference['id'] in references:
                raise ValueError('duplicate independent reference identity')
            references[reference['id']] = reference
            writer.save('REFERENCE_' + str(index).zfill(3) + '.json', {'reference': reference})
        reference_relations = {row['id']: row for row in reference_report['relations']}
        if (set(references) != set(by_id) or set(reference_relations) != {
                row['id'] for row in document['relations']}):
            raise ValueError('independent roster identities differ')
        writer.save('REFERENCE_SEAL.json', {'complete_references': len(references),
                    'all_references_saved_before_comparison': True, 'counts': result['counts']})
        phase = {'kind': 'comparisons', 'index': None, 'id': None}
        checks = load_module('_hia_qualification_checks', plan['files']['checks'])
        rows = [checks.numeric_check(case, by_id[case['id']], primary[case['id']],
                    references[case['id']]) for case in document['numeric_cases']]
        abis = [checks.abi_check(case, abi_primary[case['id']]) for case in document['abi_cases']]
        relations = [checks.relation_check(row, reference_relations, primary)
                     for row in document['relations']]
        writer.save('CHECKS.json', {'numeric': rows, 'abi': abis, 'relations': relations})
        result.update({'numeric_cases': len(rows), 'abi_cases': len(abis),
                       'checks': sum(len(x['checks']) for x in rows + abis + relations),
                       'failed_numeric': [x['id'] for x in rows if not x['pass']],
                       'failed_abi': [x['id'] for x in abis if not x['pass']],
                       'failed_relations': [x for x in relations if not x['passed']],
                       'vm_total_steps': sum(x['vm']['steps'] for x in primary.values()),
                       'vm_max_steps': max(x['vm']['steps'] for x in primary.values())})
        phase = {'kind': 'synthetic-host-metadata', 'index': None, 'id': None}
        host = load_module('_em_merge_host_metadata_controls', plan['files']['host_controls'])
        host_report = host.run_host_controls(document, json.loads(read_source(plan['files']['host_plan'])))
        writer.save('HOST_METADATA_CONTROLS.json', host_report)
        result['counts']['host_metadata_controls'] = host_report['host_controls']
        result['failed_host_metadata'] = [row['id'] for row in host_report['cases'] if not row['pass']]
        result['host_metadata_scope'] = host_report['scope']
        result['accepted'] = not (result['failed_numeric'] or result['failed_abi'] or result['failed_relations']
                                 or result['failed_host_metadata'])
        if (result['counts'] != {'input_materializers': 1, 'assemblies': 1, 'vm_calls': 44,
                'native_numeric_calls': 44, 'native_abi_calls': 8, 'reference_entries': 1,
                'reference_cases': 44, 'reference_decoded_words': 1584, 'host_metadata_controls': 6}
                or host_report.get('accepted') is not True):
            raise ValueError('exact successful work roster differs')
    except BaseException as error:
        result['accepted'] = False
        result['error'] = error_record(error)
        result['phase_at_failure'] = dict(phase)
        try:
            writer.save('FAILURE.json', {'phase': phase, 'error': result['error'],
                        'counts': result['counts'], 'saved_prefix': list(writer.files)})
        except BaseException as save_error:
            result['failure_receipt_error'] = error_record(save_error)
    finally:
        try:
            result['source_after'] = inventory(plan['files'])
            if checker is None or build_plan is None:
                raise ValueError('compiler checker was not admitted before failure')
            result['compiler_after'] = checker.source_check(Path(build_plan['root']), build_plan)
            result['runtime_after'] = runtime_identity(plan)
            result['cgroup_after'] = cgroup_snapshot(plan)
            result['compiler_origins'] = checker.require_compiler_origins(Path(plan['compiler_root']))
            if result['runtime_after'] != result['runtime_before']:
                raise ValueError('Python or fixed system-library identity changed')
            if result['source_after'] != result['source_before'] or result['compiler_after'] != result['compiler_before']:
                raise ValueError('fixed sources changed during qualification')
            if sha(Path(plan['shared_artifact']['path']).read_bytes()) != plan['shared_artifact']['sha256']:
                raise ValueError('shared library bytes changed')
            if sha((ROOT / 'NATIVE_QUALIFICATION_PLAN_001.json').read_bytes()) != args.plan_sha256:
                raise ValueError('execution plan changed')
            result['blocked_signals_at_exit'] = signal_mask_snapshot()
            result['guard_after'] = guard.snapshot()
            guard.require_protection(result['guard_after'])
            writer.verify_all()
        except BaseException as error:
            result['accepted'] = False
            result['finalization_error'] = error_record(error)
        result['entry_wall_ns_before_final_receipt'] = time.monotonic_ns() - entered
        result['usage_before_final_receipt'] = guard_module.usage()
        result['files_before_final_receipt'] = list(writer.files)
        writer.save('RESULT.json', result)
        writer.verify_all()
    print(json.dumps({k: result.get(k) for k in ('accepted', 'counts', 'numeric_cases', 'abi_cases',
                       'checks', 'failed_numeric', 'failed_abi', 'failed_relations', 'failed_host_metadata', 'error', 'finalization_error')}))
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if result['accepted'] else 1)

if __name__ == '__main__':
    main()
