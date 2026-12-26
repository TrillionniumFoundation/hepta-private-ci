#!/usr/bin/env python3
"""Bounded qualification of thirty-two frozen exact-distance STOPPING_THRESHOLD packets.

The exact symbolic oracle is independent of the HIA integer word-order bisection. The isolated
administrator-selected Core budget is recorded at every borrowed reference
case. This driver neither trains nor adopts model weights.
"""
import argparse
import hashlib
import types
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

FIXED_NUMERIC_CONTRACT = {'function': 'first_stopping_threshold_rn64', 'input_bytes': 40, 'output_bytes': 16, 'buffer_kinds': ['readbuf', 'mutbuf'], 'word_order': ['u_binary64', 'bias_binary64', 'terminal_binary64', 'strict_u64', 'scale_exponent_u64'], 'output_words': ['first_nonnegative_f64_parameter_word', 'actual_predicate_query_count_u64'], 'wire_encoding': 'u64 little endian, canonical lowercase byte hex', 'domain': 'finite u,b,T; strict in {0,1}; e in [0,1020]; abs(u),abs(b)<=2^e; T in [0,1]', 'signed_zero': 'u,b,T may have either zero sign; comparisons use real-zero equality; output t is canonical nonnegative', 'last_parameter_word': 'K=(e+1026)<<52 is 8*2^e, and K<2^63', 'predicate': 'strict=1: RN64(u+RN64(b-t))<T; strict=0: RN64(u+RN64(b-t))<=T', 'rounding': 'original qualified f64_add_word twice, round-to-nearest ties-to-even with gradual underflow', 'algorithm': 'query K once, then unsigned word-order lower_bound bisection; not constant-time direct inversion', 'maximum_middle_queries': 63, 'maximum_total_queries': 64, 'status_priority': ['extent:3', 'nonfinite in first three words:1', 'strict/e/magnitude/T domain:4'], 'normal_refusals': [1, 3, 4], 'internal_status_2': 'Impossible arithmetic/endpoint/query invariant failure; no valid oracle case expects it.', 'all_refusals_preserve_complete_output': True, 'input_read_only': True, 'workspace_bytes': 0, 'borrowed_buffers_separately_allocated': True, 'maximum_fixture_single_buffer_bytes': 41, 'source_inherited_helpers': ['shr_jam64', 'round_pack64', 'f64_add_word', 'load_word64']}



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


def module(name, path, raw):
    value = types.ModuleType(name)
    value.__file__ = str(path)
    sys.modules[name] = value
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value



def validate_compile_binding(protocol, here):
    """Bind prior compile and closed-directory gate; never guess the native image."""
    binding = protocol['actual_compile_binding']
    evidence = protocol['original_evidence']
    def read(path):
        need(type(path) is str and path in evidence, 'compile evidence must be pinned')
        return checked_file(path, evidence[path])
    need(binding['schema'] == 'hepta.stopping-threshold.actual-compile-binding.v1',
         'source-specific compile binding')
    expected_paths = {
        'compile_protocol_path': str(here / 'COMPILE_PROTOCOL.json'),
        'compile_result_path': str(here / 'compile_q1/RESULT.json'),
        'build_receipt_path': str(here / 'compile_q1/BUILD_RECEIPT.json'),
        'native_image_path': str(here / 'compile_q1/STOPPING_THRESHOLD.so')}
    for key, path in expected_paths.items():
        need(binding[key] == path, 'compile path: ' + key)
    raw_protocol = read(binding['compile_protocol_path'])
    compiled_protocol = json.loads(raw_protocol)
    compiled_result = json.loads(read(binding['compile_result_path']))
    build = json.loads(read(binding['build_receipt_path']))
    native = read(binding['native_image_path'])
    terminal = json.loads(read(binding['compile_terminal_path']))
    gate = json.loads(read(binding['final_artifact_gate_result_path']))
    gate_terminal = json.loads(read(binding['final_artifact_gate_terminal_path']))
    need(compiled_protocol['schema'] == 'hepta.stopping-threshold.compile-only-protocol.v1'
         and compiled_protocol['status'] == 'frozen_not_run'
         and compiled_protocol['operation_key'] == 'wsp25-3b67-native-stopping-threshold-compile-v1-q1',
         'prior compile protocol')
    need(compiled_result['schema'] == 'hepta.stopping-threshold.compile-only-result.v1'
         and compiled_result['passed'] is True and compiled_result['phase'] == 'completed'
         and compiled_result['protocol'] == pin(raw_protocol)
         and compiled_result['operation_key'] == compiled_protocol['operation_key']
         and compiled_result['all_source_bytes_unchanged'] is True
         and not compiled_result.get('cleanup_errors') and not compiled_result.get('after_error')
         and not compiled_result.get('error') and not compiled_result.get('artifact_limit_exceeded'),
         'complete successful compile after/cleanup record')
    need(compiled_result['Core_executions'] == compiled_result['native_executions'] ==
         compiled_result['oracle_cases'] == 0, 'prior compile did no numerical work')
    need(compiled_result['installation'] == protocol['expected_research_installation']
         and compiled_protocol['expected_research_installation'] == protocol['expected_research_installation']
         and compiled_protocol['new_sources']['STOPPING_THRESHOLD.hia'] == protocol['new_sources']['STOPPING_THRESHOLD.hia'],
         'same source and installation')
    expected = protocol['expected_compiled_kernel']
    need(build['core_sha256'] == expected['core_sha256']
         and build['native_build']['artifact_sha256'] == expected['native_sha256']
         and build['native_build']['artifact_bytes'] == expected['native_bytes']
         and pin(native) == {'bytes': expected['native_bytes'], 'sha256': expected['native_sha256']}
         and compiled_result['native_image'] == pin(native), 'compiled Core/native byte identity')
    need(build['native_build']['status'] == 'native_emitted_not_executed'
         and build['native_build']['claims']['native_execution_qualified'] is False,
         'compile is not numerical qualification')
    for observed, producer in ((terminal, binding['compile_producer']),
                               (gate_terminal, binding['final_artifact_gate_producer'])):
        need(observed['job_id'] == producer['job_id'] and observed['launch_nonce'] == producer['launch_nonce']
             and observed['state'] == 'succeeded' and type(observed['exit_code']) is int
             and observed['exit_code'] == 0 and observed['output_complete'] is True
             and observed['output_durable'] is True and observed['terminal_publication_confirmed'] is True
             and observed['cancelled'] is False and observed['timed_out'] is False,
             'reviewer-pinned authoritative complete producer')
    need(gate['schema'] == 'hepta.stopping-threshold.final-artifact-gate-result.v1'
         and gate['passed'] is True and gate['input_pins_after'] is True
         and gate['complete_output_including_result_limit_bytes'] == 33554432
         and gate['complete_output']['total_regular_file_bytes'] <= 33554432
         and gate['producer_identity'] == binding['compile_producer']
         and gate['inputs'][binding['compile_result_path']] == evidence[binding['compile_result_path']],
         'compile directory including RESULT passed independent cap gate')
    need({key: gate['complete_output']['records']['RESULT.json'][key]
          for key in ('bytes', 'sha256')} == evidence[binding['compile_result_path']],
         'snapshot contains exact compile result')
    return {'compile_result': evidence[binding['compile_result_path']],
            'compile_producer': binding['compile_producer'],
            'final_artifact_gate': evidence[binding['final_artifact_gate_result_path']],
            'expected_compiled_kernel': expected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--approval', type=Path, required=True)
    parser.add_argument('--approval-sha256', required=True)
    parser.add_argument('--approval-bytes', type=int, required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site, 'use the reviewed -I -S interpreter')
    here = Path(__file__).resolve().parent
    need(args.protocol.resolve(strict=True) == here / 'QUALIFICATION_PROTOCOL.json', 'protocol co-location')
    raw_protocol = args.protocol.read_bytes()
    p = json.loads(raw_protocol)
    need(p['schema'] == 'hepta.native-stopping-threshold-qualification-protocol.v1' and
         p['status'] == 'frozen_not_run' and p['revision'] == 1, 'frozen sixty-packet protocol')
    need(args.protocol.resolve(strict=True) == here / 'QUALIFICATION_PROTOCOL.json', 'fixed protocol path')
    need(hashlib.sha256(raw_protocol).hexdigest() == args.protocol_sha256, 'exact entry protocol pin')
    need(args.approval.resolve(strict=True) == here / 'ROOT_QUALIFICATION_APPROVAL.json', 'fixed independent approval path')
    approval_raw = checked_file(args.approval, {'bytes': args.approval_bytes, 'sha256': args.approval_sha256})
    approval = json.loads(approval_raw)
    need(approval.get('schema') == 'hepta.native-stopping-threshold.qualification-approval.v1' and approval.get('approved') is True and approval.get('operation_key') == p['operation_key']
         and approval.get('protocol') == pin(raw_protocol)
         and approval.get('runner') == p['new_sources']['QUALIFY.py'], 'independent exact entry approval')
    need(canonical(p['numeric_contract']) == canonical(FIXED_NUMERIC_CONTRACT), 'exact finite two-add threshold contract')
    os.umask(0o077)
    output = Path(p['operation_root'])
    need(output == here / 'run_q1' and here.resolve(strict=True) == here, 'fixed isolated operation root')
    output.mkdir(mode=0o700, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    result = {'schema': 'hepta.native-stopping-threshold-qualification-result.v1', 'passed': False,
              'protocol': pin(raw_protocol), 'model_forwards': 0, 'backward': 0,
              'owned_slot_invocations': 0, 'live_model_mutated': False,
              'Torch_equivalence_claim': False, 'production_adoption': False,
              'failures': [], 'phase': 'preflight',
              'revision': 1, 'Core_top_level_cases': None, 'native_top_level_calls': None,
              'oracle_completed_cases': 0, 'oracle_case_generator_invocations': 0,
              'oracle_expected_calls_attempted': 0}
    service = journal = None
    sources_raw = {}
    oracle = None
    def write(name, value):
        raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
        need(len(raw) <= 8 * 1024 * 1024, 'bounded top-level artifact')
        with (output / name).open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        return pin(raw)
    def expire(*_):
        raise TimeoutError('fixed STOPPING_THRESHOLD-qualification main-body deadline')
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(p['resources']['main_alarm_seconds'])
    source = dependencies = dependency_root = inventory = linker_file = None
    prior_paths = p['original_evidence']
    def verify_pinned_inputs_after():
        for name, identity in p['new_sources'].items():
            sources_raw[name] = checked_file(here / name, identity)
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
        need(checked_file(args.approval, pin(approval_raw)) == approval_raw, 'approval unchanged')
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
            sources_raw[name] = checked_file(here / name, identity)
        prior_paths = p['original_evidence']
        for path, identity in prior_paths.items():
            checked_file(path, identity)
        result['original_evidence_before'] = 'all pinned files matched'
        result['separate_compile_evidence'] = validate_compile_binding(p, here)
        static = json.loads(sources_raw['STATIC_BOUND.json'])
        need(static['single_invocation_tick_upper'] == p['static_fixture_tick_upper'] == 116927
             and static['source_sha256'] == p['new_sources']['STOPPING_THRESHOLD.hia']['sha256']
             and p['context_budget']['max_core_steps_per_case'] == 10000000,
             'source-bound static tick and unchanged per-case budget')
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
        case_source = module('fixed_stopping_threshold_cases', here / 'CASES.py', sources_raw['CASES.py'])
        module('rn64_reference', here / 'rn64_reference.py', sources_raw['rn64_reference.py'])
        module('threshold_inverse', here / 'threshold_inverse.py', sources_raw['threshold_inverse.py'])
        reference = module('independent_stopping_threshold_reference', here / 'REFERENCE.py', sources_raw['REFERENCE.py'])
        result['phase'] = 'independent_oracle'
        result['oracle_case_generator_invocations'] = 1
        groups = case_source.grouped_cases()
        need({name: len(rows) for name, rows in groups.items()} == p['case_counts'], 'predeclared case counts')
        cases = [case for name in ('stopping_threshold',) for case in groups[name]]
        need(len(cases) == p['total_cases'] == 60 and len({case['id'] for case in cases}) == len(cases), 'frozen unique case axis')
        oracle_started = time.monotonic()
        oracle = []
        for case in cases:
            result['oracle_expected_calls_attempted'] += 1
            row = {**case, 'expected_symbolic_buffers': reference.expected(case)}
            row['expected_observation'] = reference.observation(row, row['expected_symbolic_buffers'])
            oracle.append(row)
            result['oracle_completed_cases'] = len(oracle)
        need([row['id'] for row in oracle] == p['case_axis'], 'complete frozen symbolic order')
        need(all(type(row['expected_symbolic_buffers']) is dict and
                 set(row['expected_symbolic_buffers']) == {'status', 'output_hex', 'oracle'}
                 for row in oracle), 'complete independent threshold output')
        need(all(type(row['expected_symbolic_buffers']['status']) is int and
                 row['expected_observation']['values'][0] in (0, 1, 3, 4)
                 for row in oracle), 'bounded status and exact byte arguments')
        status_counts = {str(k): sum(row['expected_symbolic_buffers']['status'] == k
            for row in oracle) for k in (0, 1, 3, 4)}
        need(status_counts == p['oracle_status_counts'] == {'0': 40, '1': 6, '3': 4, '4': 10},
             'fixed hand-threshold and refusal partition')
        diagnostics = []
        for row in oracle:
            independent = row['expected_symbolic_buffers']
            need(independent['status'] == row['contract_expected_status'], 'declared oracle status')
            out = bytes.fromhex(independent['output_hex'])
            initial = bytes.fromhex(row['arguments'][1]['bytes_hex'])
            if independent['status'] == 0:
                first, count = (int.from_bytes(out[:8], 'little'), int.from_bytes(out[8:], 'little'))
                diag = independent['oracle']
                need(type(row['hand_threshold_word']) is int and first == row['hand_threshold_word']
                     and len(out) == 16 and type(diag) is dict
                     and count == diag['native_predicate_queries_expected'] and 1 <= count <= 64
                     and diag['oracle_floating_point_search_queries'] == 0
                     and diag['integer_rank_path_is_accounting_only'] is True,
                     'direct inverse, original hand threshold, and query-accounting agreement')
                diagnostics.append(diag)
            else:
                need(independent['oracle'] is None and out == initial,
                     'refusal has no inverse call and preserves full output sentinel')
        need(len(diagnostics) == 40, 'forty independent inverse results')
        result['oracle_status_counts'] = status_counts
        result['oracle_top_level_cases'] = len(oracle)
        result['oracle_accounting'] = {
            'case_generator_invocations': 1, 'expected_invocations': len(oracle),
            'direct_inverse_successful_calls': len(diagnostics),
            'inverse_verification_predicates': sum(x['independent_inverse_verification_predicates'] for x in diagnostics),
            'inverse_verification_RN_additions': sum(x['independent_inverse_verification_rn_additions'] for x in diagnostics),
            'inverse_fraction_conversions': sum(x['independent_inverse_fraction_conversions'] for x in diagnostics),
            'floating_point_search_queries': 0,
            'expected_native_predicate_queries_per_complete_pass': sum(x['native_predicate_queries_expected'] for x in diagnostics),
            'integer_count_path_is_only_accounting_not_second_threshold_oracle': True,
            'new_data_model_or_policy_calls': 0}
        result['oracle_wall_seconds'] = time.monotonic() - oracle_started
        result['oracle'] = write('ORACLE.json', {'cases': oracle, 'new_model_calls': 0})
        workload = {'schema': 'hepta.hia.agent.workload.v2',
            'foreign_buffer_exports': [{'function': name, 'max_buffer_bytes': 41}
                                       for name in ('first_stopping_threshold_rn64',)],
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
        candidate = program.import_program(sources_raw['STOPPING_THRESHOLD.hia'].decode('utf-8'), format='hia-asm.v1')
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
        need(build_record['core_sha256'] == p['expected_compiled_kernel']['core_sha256']
             and build_record['native_build']['artifact_sha256'] ==
                 p['expected_compiled_kernel']['native_sha256']
             and build_record['native_build']['artifact_bytes'] ==
                 p['expected_compiled_kernel']['native_bytes'],
             'separate compile-only receipt must match this exact Core and native image')
        result['compile_accounting'] = {
            'candidate_imports': 1, 'core_admission_tool_requests': 1,
            'hia_emit_requests': 1, 'encoding_rederivation_requests': 1,
            'arithmetic_entrypoint_probes_before_evaluate': 0,
            'zero_workload_evaluations': 0,
            'same_implementation_rederivation_is_not_independent_refinement': True}
        receipts = [verified['verification_receipt'], encoded['verification_receipt']]
        result['phase'] = 'bounded_stopping_threshold_qualification'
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
             'exact stopping threshold qualification incomplete; retain actual prefix')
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
                     'exact stopping threshold packet mismatch: ' + expected['id'] + ':' + label)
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
        need(native_count == core_count == 2 * p['total_cases'] == 120, 'two complete fixed passes; no warmup')
        qsum = result['oracle_accounting']['expected_native_predicate_queries_per_complete_pass']
        result['nested_predicate_accounting_from_full_output_agreement'] = {
            'Core_predicates': 2 * qsum, 'native_predicates': 2 * qsum,
            'Core_RN64_add_word_calls': 4 * qsum, 'native_RN64_add_word_calls': 4 * qsum,
            'standalone_primitive_invocations': 0,
            'scope': 'Each successful observed full output includes the exact count; guards make no predicate call.'}
        result.update(native_top_level_calls=native_count, Core_top_level_cases=core_count,
                      independent_reference_top_level_cases=len(oracle),
                      core_case_ticks=core_ticks,
                      native_image=write('STOPPING_THRESHOLD.so', program.read(built['native_artifact'])),
                      evaluation_file=evaluation_identity, measurement_artifact=pin(raw_measurements),
                      successful_workload_scope_only=True)
        for name, identity in p['new_sources'].items():
            sources_raw[name] = checked_file(here / name, identity)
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
        if oracle is not None:
            prefix = [row['expected_symbolic_buffers']['oracle'] for row in oracle
                      if row['expected_symbolic_buffers']['oracle'] is not None]
            result['saved_oracle_prefix_accounting'] = {
                'completed_cases': len(oracle), 'completed_inverse_calls': len(prefix),
                'completed_inverse_RN_additions': sum(x['independent_inverse_verification_rn_additions'] for x in prefix),
                'completed_inverse_fraction_conversions': sum(x['independent_inverse_fraction_conversions'] for x in prefix),
                'unfinished_expected_call_internal_work': None if result['oracle_expected_calls_attempted'] != len(oracle) else 0,
                'scope': 'Completed saved prefix only; interrupted expected-call internals are unknown.'}
        result['cleanup_wall_seconds'] = time.monotonic() - cleanup_started
        result['wall_seconds'] = time.monotonic() - started
        result['coordinator_CPU_seconds'] = time.process_time() - cpu
        result['coordinator_maxrss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result['finished_child_CPU_seconds'] = (
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime +
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime)
        result['final_artifact_gate_required'] = True
        result['artifact_cap_scope'] = 'Pre-RESULT sanity only; full acceptance requires independent post-RESULT closed-directory gate.'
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
