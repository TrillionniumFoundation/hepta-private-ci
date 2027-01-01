#!/usr/bin/env python3
"""Bounded qualification of twelve frozen full-size LDL159 packets.

The exact symbolic oracle is independent of the HIA LDL routine. The isolated
administrator-selected Core budget is recorded at every borrowed reference
case. This driver neither trains nor adopts model weights.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import resource
from pathlib import Path
import signal
import shutil
import stat
import sys
import time
import traceback

sys.dont_write_bytecode = True


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def checked_file(path, expected):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and path.resolve(strict=True) == path and
         before.st_uid in (0, os.getuid()) and before.st_nlink == 1 and not before.st_mode & 0o022 and
         before.st_size <= 8 * 1024 * 1024, 'ordinary pinned source')
    raw = path.read_bytes()
    after = path.lstat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), 'source changed during read')
    need(pin(raw) == expected, 'source pin differs: ' + path.name)
    return raw


def package_identity(root):
    paths = {}
    total = 0
    package = root / 'hepta'
    need(package.is_dir() and package.resolve(strict=True) == package, 'fixed Hepta source')
    for path in sorted(package.rglob('*')):
        need(not path.is_symlink() and '__pycache__' not in path.parts and path.suffix != '.pyc',
             'unlinked source without mutable bytecode')
        if path.is_dir():
            continue
        raw = path.read_bytes()
        total += len(raw)
        need(path.is_file() and len(paths) < 2048 and total <= 64 * 1024 * 1024, 'Hepta source bound')
        paths[str(path.relative_to(root))] = hashlib.sha256(raw).hexdigest()
    return hashlib.sha256(canonical(paths)).hexdigest()


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site, 'use the reviewed -I -S interpreter')
    here = Path(__file__).resolve().parent
    need(args.protocol.resolve(strict=True) == here / 'PROTOCOL.json', 'protocol co-location')
    raw_protocol = args.protocol.read_bytes()
    p = json.loads(raw_protocol)
    need(p['schema'] == 'hepta.native-lsq159-qualification-protocol.v1' and
         p['status'] == 'frozen_not_run' and p['revision'] == 1, 'frozen twelve-packet protocol')
    os.umask(0o077)
    output = Path(p['operation_root'])
    need(output == here / 'run_q1' and here.resolve(strict=True) == here, 'fixed isolated operation root')
    output.mkdir(mode=0o700, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    result = {'schema': 'hepta.native-lsq159-qualification-result.v1', 'passed': False,
              'protocol': pin(raw_protocol), 'model_forwards': 0, 'backward': 0,
              'owned_slot_invocations': 0, 'live_model_mutated': False,
              'Torch_equivalence_claim': False, 'production_adoption': False,
              'failures': [], 'phase': 'preflight',
              'revision': 1, 'Core_top_level_cases': None, 'native_top_level_calls': None,
              'oracle_completed_cases': 0, 'oracle_case_generator_invocations': 0}
    service = journal = None
    oracle = None
    def write(name, value):
        raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
        need(len(raw) <= 8 * 1024 * 1024, 'bounded top-level artifact')
        with (output / name).open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        return pin(raw)
    def expire(*_):
        raise TimeoutError('fixed LDL159-qualification main-body deadline')
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(p['resources']['main_alarm_seconds'])
    source = dependencies = dependency_root = inventory = linker_file = None
    prior_paths = p['original_evidence']
    def verify_pinned_inputs_after():
        for name, identity in p['new_sources'].items():
            checked_file(here / name, identity)
        need(args.protocol.read_bytes() == raw_protocol, 'protocol unchanged after run')
        for path, identity in prior_paths.items():
            checked_file(path, identity)
        if source is not None:
            need(package_identity(source) == p['hepta_package_sha256'], 'research source unchanged')
            for name, identity in p['hepta_support_sources'].items():
                checked_file(source / name, identity)
        if linker_file is not None:
            need(hashlib.sha256(linker_file.read_bytes()).hexdigest() ==
                 p['expected_linker']['sha256'], 'linker unchanged')
        if dependencies is not None:
            checked_file(dependencies['inventory'], dependencies['inventory_identity'])
        if dependency_root is not None and inventory is not None:
            for name in dependencies['active_files']:
                checked_file(dependency_root / name,
                             {k: inventory['files'][name][k] for k in ('bytes', 'sha256')})
        return 'all reached source, evidence, dependency and control pins unchanged'
    try:
        resource.setrlimit(resource.RLIMIT_AS,
                          (p['resources']['address_space_bytes'],) * 2)
        resource.setrlimit(resource.RLIMIT_CPU,
                          (p['resources']['cpu_soft_seconds'], p['resources']['cpu_hard_seconds']))
        resource.setrlimit(resource.RLIMIT_FSIZE,
                          (p['resources']['per_file_limit_bytes'],) * 2)
        result['process_limits'] = {name: list(resource.getrlimit(limit))
            for name, limit in [('AS', resource.RLIMIT_AS),
                                ('CPU', resource.RLIMIT_CPU), ('FSIZE', resource.RLIMIT_FSIZE)]}
        need(not any(name.startswith('HEPTA_HIA_') for name in os.environ),
             'no ambient compiler, helper, or native-profile selectors')
        memory = {line.split(':', 1)[0]: int(line.split()[1]) * 1024
                  for line in Path('/proc/meminfo').read_text().splitlines() if ':' in line}
        space = os.statvfs(output)
        available = space.f_bavail * space.f_frsize
        need(memory['MemAvailable'] >= p['resources']['minimum_host_memory_bytes'] and
             available >= p['resources']['minimum_output_filesystem_free_bytes'], 'fixed resource preflight')
        result['resource_preflight'] = {'MemAvailable_bytes': memory['MemAvailable'],
                                        'output_filesystem_available_bytes': available}
        linker = p['expected_linker']
        found_linker = shutil.which('ld')
        need(found_linker is not None and str(Path(found_linker).resolve(strict=True)) == linker['path'],
             'original GNU ld selection')
        linker_file = Path(linker['path'])
        need(linker_file.is_file() and linker_file.stat().st_size <= 16 * 1024 * 1024 and
             hashlib.sha256(linker_file.read_bytes()).hexdigest() == linker['sha256'], 'original linker bytes')
        for name, identity in p['new_sources'].items():
            checked_file(here / name, identity)
        prior_paths = p['original_evidence']
        for path, identity in prior_paths.items():
            checked_file(path, identity)
        result['original_evidence_before'] = 'all pinned files matched'
        source = Path(p['hepta_source'])
        need(package_identity(source) == p['hepta_package_sha256'], 'Hepta package identity')
        for name, identity in p['hepta_support_sources'].items():
            checked_file(source / name, identity)
        dependencies = p['dependencies']
        inventory_raw = checked_file(dependencies['inventory'], dependencies['inventory_identity'])
        inventory = json.loads(inventory_raw)
        need(sys.version == inventory['python'] and sys.executable == '/usr/bin/python3', 'fixed existing interpreter')
        dependency_root = Path(dependencies['root'])
        need(dependency_root.resolve(strict=True) == dependency_root and
             stat.S_IMODE(dependency_root.stat().st_mode) == 0o700 and
             dependency_root.stat().st_uid == os.getuid(), 'private dependency directory')
        actual, directories = set(), set()
        for path in dependency_root.rglob('*'):
            info = path.lstat()
            need(path.resolve(strict=True) == path and info.st_uid == os.getuid() and
                 (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)), 'ordinary owned dependency entries')
            (directories if stat.S_ISDIR(info.st_mode) else actual).add(str(path.relative_to(dependency_root)))
        need(actual == set(dependencies['active_files']), 'fixed complete dependency closure')
        expected_directories = {str(parent) for name in actual for parent in Path(name).parents if str(parent) != '.'}
        need(directories == expected_directories, 'no unpinned dependency directories')
        for name in dependencies['active_files']:
            checked_file(dependency_root / name, {k: inventory['files'][name][k] for k in ('bytes', 'sha256')})
        temporary = output / 'tmp'
        temporary.mkdir(mode=0o700)
        os.environ['TMPDIR'] = str(temporary)
        import tempfile
        need(Path(tempfile.gettempdir()) == temporary, 'task-private temporary root')
        result['initialization_wall_seconds'] = time.monotonic() - started
        case_source = module('fixed_ldl159_cases', here / 'reference_prepare_v1' / 'CASES.py')
        reference = module('independent_ldl159_reference', here / 'reference_prepare_v1' / 'REFERENCE.py')
        result['phase'] = 'independent_oracle'
        result['oracle_case_generator_invocations'] = 1
        groups = case_source.grouped_cases()
        need({name: len(rows) for name, rows in groups.items()} == p['case_counts'], 'predeclared case counts')
        cases = [case for name in ('ldl',) for case in groups[name]]
        need(len(cases) == p['total_cases'] == 12 and len({case['id'] for case in cases}) == len(cases), 'frozen unique case axis')
        oracle_started = time.monotonic()
        oracle = []
        for case in cases:
            row = {**case, 'expected_symbolic_buffers': reference.expected(case)}
            row['expected_observation'] = reference.observation(row, row['expected_symbolic_buffers'])
            oracle.append(row)
            result['oracle_completed_cases'] = len(oracle)
        need([row['id'] for row in oracle] == p['case_axis'], 'complete frozen symbolic order')
        need(all(type(row['expected_symbolic_buffers']) is dict and
                 set(row['expected_symbolic_buffers']) ==
                    {'status', 'workspace_hex', 'output_hex'} for row in oracle),
             'complete independent symbolic buffers')
        need(all(type(row['expected_symbolic_buffers']['status']) is int and
                 row['expected_observation']['values'][0] in (0, 1, 2, 3, 5, 6, 7)
                 for row in oracle), 'bounded numeric status and exact byte arguments')
        result['oracle_top_level_cases'] = len(oracle)
        result['oracle_accounting'] = {
            'case_generator_invocations': 1, 'expected_invocations': len(oracle),
            'full_size_packets_including_guards': len(groups['ldl']),
            'generic_ldl_or_solve_reference_calls': 0,
            'independent_closed_form_rational_reference_only': True}
        result['oracle_wall_seconds'] = time.monotonic() - oracle_started
        result['oracle'] = write('ORACLE.json', {'cases': oracle, 'new_model_calls': 0})
        workload = {'schema': 'hepta.hia.agent.workload.v2',
            'foreign_buffer_exports': [{'function': name, 'max_buffer_bytes': 68696}
                                       for name in ('ldl159_rne',)],
            # Keep the independent oracle outside the runner: a disagreement
            # must leave the complete Core/native receipt available for review.
            # The driver below requires exact agreement with every oracle byte.
            'cases': [{'function': row['function'], 'arguments': row['arguments']}
                      for row in oracle], 'warmup_iterations': 0, 'repetitions': 1}
        result['workload'] = write('WORKLOAD.json', workload)
        sys.path[:0] = [str(dependency_root), str(source)]
        from hepta.hia_agent_service import HIAAgentService
        from tools.hia_agent_native_qualification import Session, ToolClient
        need('torch' not in sys.modules and 'numpy' not in sys.modules, 'no numeric framework import')
        service = HIAAgentService(output / 'service', artifact_roots=(str(output),),
                                  core_step_profile=p['core_step_profile'])
        need(service.identities == p['expected_research_installation'],
             'actual research worker/backend/catalog identities')
        result['installation'] = dict(service.identities)
        result['core_step_policy'] = p['core_step_policy']
        need(all(getattr(service, field) is None for field in (
            'producer', 'scalar_call_execution', 'hosted_scalar', 'typed_workspace',
            'complete_pipeline_source')), 'original direct native producer only')
        journal = (output / 'JOURNAL.jsonl').open('xb')
        def record(value):
            journal.write(canonical(value) + b'\n'); journal.flush(); os.fsync(journal.fileno())
        client = ToolClient(service.call, validate=True, journal=record)
        class PinnedWorkloadSession(Session):
            workload_artifact_requests = 0
            def artifact(self, content):
                if content is not workload:
                    return super().artifact(content)
                need(self.workload_artifact_requests == 0, 'single workload artifact handoff')
                checked_file(output / 'WORKLOAD.json', result['workload'])
                self.workload_artifact_requests += 1
                result['workload_artifact_requests'] = self.workload_artifact_requests
                artifact = self.client.result('hia_artifact', self.arguments(
                    context=False, artifact_profile=self.profiles['artifact'],
                    source={'kind': 'path', 'path': str(output / 'WORKLOAD.json'),
                            'expected_sha256': result['workload']['sha256'],
                            'max_bytes': result['workload']['bytes']}))['artifact']
                need(artifact['sha256'] == result['workload']['sha256'],
                     'official workload artifact must bind actual pinned file')
                result['workload_artifact'] = artifact
                return artifact
        result['phase'] = 'artifact_context_admission'
        program = PinnedWorkloadSession(client, prefix=p['operation_key'])
        program.freeze(workload, budget=p['context_budget'])
        need(program.workload_artifact_requests == 1, 'one pinned path handoff')
        result['phase'] = 'compile'
        candidate = program.import_program((here / 'LDL159.hia').read_text(), format='hia-asm.v1')
        verified = program.verify(candidate)
        write('CORE_VERIFICATION.json', verified)
        built = program.emit(candidate, receipts=[verified['verification_receipt']])
        write('BUILD.json', built)
        encoded = program.encoding(candidate, built)
        write('ENCODING.json', encoded)
        need(all(row['status'] == 'proved' for row in encoded['checks']), 'encoding verification incomplete')
        build_record = program.read_json(built['build_receipt'])
        write('BUILD_RECEIPT.json', build_record)
        need(build_record['native_build']['status'] == 'native_emitted_not_executed' and
             build_record['native_build']['claims']['native_execution_qualified'] is False,
             'compilation receipt must not stand for arithmetic execution')
        need(build_record['native_build']['toolchain'] == linker, 'actual linker identity differs from original')
        need(build_record['core_sha256'] == p['expected_unchanged_kernel']['core_sha256']
             and build_record['native_build']['artifact_sha256'] ==
                 p['expected_unchanged_kernel']['native_sha256']
             and build_record['native_build']['artifact_bytes'] ==
                 p['expected_unchanged_kernel']['native_bytes'],
             'budget-only source changes must preserve this exact Core and native image')
        result['compile_accounting'] = {
            'candidate_imports': 1, 'core_admission_tool_requests': 1,
            'hia_emit_requests': 1, 'encoding_rederivation_requests': 1,
            'arithmetic_entrypoint_probes_before_evaluate': 0,
            'zero_workload_evaluations': 0,
            'same_implementation_rederivation_is_not_independent_refinement': True}
        receipts = [verified['verification_receipt'], encoded['verification_receipt']]
        result['phase'] = 'bounded_full_ldl_qualification'
        evaluated = program.evaluate(built, built, receipts=receipts)
        evaluation_identity = write('EVALUATION.json', evaluated)
        raw_measurements = program.read(evaluated['measurements'])
        write('MEASUREMENTS.json', raw_measurements)
        measurements = json.loads(raw_measurements)
        result['full_cost_ledger'] = write('FULL_COST_LEDGER.json',
            program.read(evaluated['full_cost_ledger']))
        result['actual_batch_receipts'] = {
            key: {label: {field: value for field, value in run.items() if field != 'report'}
                  for label, run in measurements.get(key, {}).items()}
            for key in ('reference_runs', 'native_runs')}
        result['reference_observation_prefixes'] = {
            label: {'reported_cases': len((run.get('report') or {}).get('observations', [])),
                    'complete': (run.get('report') or {}).get('complete')}
            for label, run in measurements.get('reference_runs', {}).items()}
        need(evaluated['termination_confirmed'] and evaluated['report_complete'] and
             evaluated['planned_workload_complete'] and evaluated['outcome'] == 'unchanged',
             'full LDL qualification incomplete; retain actual prefix')
        need(measurements.get('core_step_policy') == p['core_step_policy'],
             'measurement policy identity')
        for run in measurements['reference_runs'].values():
            need(run['report']['core_step_policy'] == p['core_step_policy'],
                 'reference child report policy identity')
        rows = measurements['observations']
        core_ticks = {'baseline_vm': [], 'candidate_vm': []}
        need(measurements['planned_cases'] == len(rows) == len(oracle), 'actual complete observation axis')
        native_count = core_count = 0
        for index, (row, expected) in enumerate(zip(rows, oracle)):
            need(row['index'] == index and row['function'] == expected['function'] and
                 row['arguments'] == expected['arguments'], 'actual input identity')
            for label in ('baseline_vm', 'candidate_vm', 'baseline_native', 'candidate_native'):
                observed = row[label]
                projection = {key: observed[key] for key in expected['expected_observation']}
                need(projection == expected['expected_observation'],
                     'exact LDL packet mismatch: ' + expected['id'] + ':' + label)
                if label.endswith('_native'):
                    native_count += 1
                else:
                    ledger = observed['ledger']
                    need(ledger.get('core_step_policy') == p['core_step_policy']
                         and type(ledger['steps']) is int
                         and 1 <= ledger['steps'] <= p['static_fixture_tick_upper'],
                         'actual Core ticks exceed the source-bound fixture claim')
                    core_ticks[label].append({'id': expected['id'], 'steps': ledger['steps']})
                    core_count += 1
        need(native_count == core_count == 2 * p['total_cases'], 'two complete fixed passes; no warmup')
        result.update(native_top_level_calls=native_count, Core_top_level_cases=core_count,
                      independent_reference_top_level_cases=len(oracle),
                      core_case_ticks=core_ticks,
                      native_image=write('LDL159.so', program.read(built['native_artifact'])),
                      evaluation_file=evaluation_identity, measurement_artifact=pin(raw_measurements),
                      successful_workload_scope_only=True)
        for name, identity in p['new_sources'].items():
            checked_file(here / name, identity)
        need(args.protocol.read_bytes() == raw_protocol and
             package_identity(source) == p['hepta_package_sha256'], 'source identities unchanged')
        need(hashlib.sha256(linker_file.read_bytes()).hexdigest() == linker['sha256'], 'linker unchanged')
        for name, identity in p['hepta_support_sources'].items():
            checked_file(source / name, identity)
        need(checked_file(dependencies['inventory'], dependencies['inventory_identity']) == inventory_raw,
             'original dependency inventory unchanged')
        for name in dependencies['active_files']:
            checked_file(dependency_root / name, {k: inventory['files'][name][k] for k in ('bytes', 'sha256')})
        for path, identity in prior_paths.items():
            checked_file(path, identity)
        checked_file(output / 'ORACLE.json', result['oracle'])
        checked_file(output / 'WORKLOAD.json', result['workload'])
        result['original_evidence_after'] = 'all pinned files unchanged'
        need('torch' not in sys.modules and 'numpy' not in sys.modules, 'no framework execution')
        result['passed'] = True
        result['phase'] = 'complete'
    except BaseException as error:
        result['failures'].append({'phase': result['phase'], 'type': type(error).__name__,
                                   'message': str(error), 'traceback': traceback.format_exc()})
    finally:
        signal.alarm(0)
        cleanup_started = time.monotonic()
        for name, handle in (('service', service), ('journal', journal)):
            if handle is not None:
                try:
                    handle.close()
                except BaseException as error:
                    result['passed'] = False
                    result['failures'].append({'phase': 'cleanup:' + name, 'type': type(error).__name__, 'message': str(error)})
        try:
            result['pinned_inputs_after'] = verify_pinned_inputs_after()
        except BaseException as error:
            result['passed'] = False
            result['failures'].append({'phase': 'postcheck', 'type': type(error).__name__,
                                       'message': str(error)})
        if not result['passed'] and oracle is not None and not (output / 'ORACLE.json').exists():
            result['oracle_completed_prefix'] = write('ORACLE_PREFIX.json', {'cases': oracle})
        result['cleanup_wall_seconds'] = time.monotonic() - cleanup_started
        result['wall_seconds'] = time.monotonic() - started
        result['coordinator_CPU_seconds'] = time.process_time() - cpu
        result['coordinator_maxrss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['finished_child_CPU_seconds'] = (
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime +
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime)
        result['artifact_bytes_before_result'] = sum(f.stat().st_size for f in output.rglob('*') if f.is_file())
        if result['artifact_bytes_before_result'] > p['resources']['artifact_limit_bytes']:
            result['passed'] = False
            result['failures'].append({'phase': 'artifact_limit', 'message': 'fixed bound exceeded; no evidence removed'})
        identity = write('RESULT.json', result)
        print(json.dumps({'passed': result['passed'], 'result': identity,
                          'model_forwards': 0, 'wall_seconds': result['wall_seconds']}, sort_keys=True), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
