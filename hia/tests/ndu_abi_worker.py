"""One NDU native gate, consuming one independently admitted Rust reference."""

from concurrent.futures import ThreadPoolExecutor
import ctypes
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ndu_abi_report as abi
import ndu_reference_report as originals
import ndu_original_runtime as runtime
import ndu_original_inputs as inputs
import ndu_aggregation_sequence_reader as sequences


ROOT = runtime.ROOT
SHARED_QUALIFICATION_PATHS = originals.HELPERS + (
    'hia/ndu_abi_report.py', 'hia/tests/ndu_abi_worker.py',
    'hia/tests/fixtures/ndu_original_reference/source-manifest.json',
    'hia/tests/fixtures/ndu_original_reference/dependency-source-manifest.json',
    'hia/tests/fixtures/ndu_original_reference/original-source-authority.json',
)


class Probe:
    def __init__(self, library, symbol, trace):
        self.handle = ctypes.CDLL(str(library))
        self.function = getattr(self.handle, symbol)
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.trace, self.symbol = trace, symbol

    def call(self, call):
        guard = abi.GUARD
        buffers = [bytearray(guard + body + guard) for body in (
            call['source'], bytes([call['fill']]) * call['capacity'],
            bytes([call['fill'] ^ 0xFF]) * call['workspace'])]
        before = tuple(bytes(buffer) for buffer in buffers)
        arrays = [(ctypes.c_ubyte * len(buffer)).from_buffer(buffer) for buffer in buffers]
        pointers = [ctypes.cast(ctypes.byref(array, len(guard)), ctypes.c_void_p) for array in arrays]
        actual, passed = None, False
        self.trace.begin(call)
        try:
            actual = self.function(pointers[0], len(call['source']), pointers[1], call['capacity'],
                                   pointers[2], call['workspace'])
            expected = call['expected']
            code = len(expected) if type(expected) is bytes else expected
            abi.require(actual == code and bytes(buffers[0]) == before[0], 'native return or complete input changed')
            wanted = bytearray(before[1])
            if type(expected) is bytes:
                wanted[len(guard):len(guard) + len(expected)] = expected
            abi.require(buffers[1] == wanted, 'complete output bytes, tail or guards differ')
            if type(expected) is not bytes or call['expected_workspace'] is not None:
                wanted_work = bytearray(before[2])
                if type(expected) is bytes:
                    state = call['expected_workspace']
                    wanted_work[len(guard):len(guard) + len(state)] = state
                abi.require(buffers[2] == wanted_work, 'complete workspace bytes differ')
            else:
                dimensions = struct.unpack_from('<Q', call['source'], 8)[0]
                _, writable = inputs.preference_sizes(dimensions)
                abi.require(bytes(buffers[2][:len(guard)]) == before[2][:len(guard)]
                            and bytes(buffers[2][len(guard) + writable:]) == before[2][len(guard) + writable:],
                            'preference workspace guard or capacity tail differs')
            observed = abi.actual_buffers(call, buffers, actual)
            abi.check_actual(call, observed)
            reply = bytes(buffers[1][len(guard):len(guard) + actual]) if type(call['expected']) is bytes else actual
            sequence = None
            if call['sequence'] is not None:
                case_id, chunk_index = call['sequence']
                workspace = bytes(buffers[2][len(guard):len(guard) + len(call['expected_workspace'])])
                sequence = sequences.NativeChunkObservation(
                    case_id=case_id, chunk_index=chunk_index, symbol=self.symbol, source=call['source'],
                    returned_length=actual, reply=reply, workspace_prefix=workspace,
                    input_unchanged=bytes(buffers[0]) == before[0],
                    input_guards_unchanged=bytes(buffers[0][:len(guard)]) == guard and bytes(buffers[0][-len(guard):]) == guard,
                    output_guards_unchanged=bytes(buffers[1][:len(guard)]) == guard and bytes(buffers[1][-len(guard):]) == guard,
                    output_tail_unchanged=bytes(buffers[1][len(guard) + actual:]) == before[1][len(guard) + actual:],
                    workspace_guards_unchanged=bytes(buffers[2][:len(guard)]) == guard and bytes(buffers[2][-len(guard):]) == guard,
                    workspace_tail_unchanged=bytes(buffers[2][len(guard) + len(workspace):]) == before[2][len(guard) + len(workspace):])
            passed = True
            return reply, sequence
        finally:
            if actual is not None:
                self.trace.returned(call, buffers, actual, passed)


def current_sources(module, paths, report):
    contract_path = ROOT / 'hia' / (module + '.buffer_contract.json')
    source = ROOT / 'hia' / (module + '.hepta')
    contract = json.loads(contract_path.read_bytes())
    source_info = runtime.identity(source)
    abi.require(contract['source_bytes'] == source_info['bytes']
                and contract['source_sha256'] == source_info['sha256']
                and contract['abi'] == 'borrowed-buffers-u32-v1', 'current NDU buffer contract differs')
    expected = list(paths + SHARED_QUALIFICATION_PATHS)
    rows = contract['qualification_sources']
    abi.require(type(rows) is list and [row.get('path') for row in rows] == expected
                and len(set(expected)) == len(expected), 'NDU qualification input scope differs')
    bound = {str(source): source_info, str(contract_path): runtime.identity(contract_path)}
    for row in rows:
        abi.require(type(row) is dict and set(row) in ({"path", "bytes", "sha256"}, {"path", "bytes", "sha256", "git_blob"})
                    and type(row["bytes"]) is int, "qualification row fields differ")
        info = runtime.identity(ROOT / row['path'])
        abi.require(originals.info_equal(row, info), 'current qualification input differs: ' + row['path'])
        if "git_blob" in row:
            raw = (ROOT / row["path"]).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            abi.require(hashlib.sha256(raw).hexdigest() == row["sha256"] and blob == row["git_blob"],
                        "qualification Git blob differs: " + row["path"])
        bound[info['path']] = info
    abi.require(json.loads((ROOT / 'hia/toolchain.json').read_bytes())['revision'] == contract['hepta_revision']
                == 'dc7c2d68440cc030426054e19665b6f20a85290a'
                and json.loads((ROOT / 'hia/toolchain.json').read_bytes())['bootstrap_sha256']
                == '515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a',
                'current product parent/compiler binding differs')
    report['current_qualification_sources'] = rows
    return bound


def observation_json(observation):
    return {key: value.hex() if type(value) is bytes else value for key, value in asdict(observation).items()}


def run(module, args, qualification_paths):
    started = time.monotonic()
    report_path = args.report.absolute()
    abi.require(not report_path.exists(), 'new NDU ABI report required')
    work = report_path.parent / (report_path.stem + '-work')
    work.mkdir(mode=0o700, exist_ok=False)
    mode = 'aggregation' if module == 'ndu_aggregation' else 'preference'
    report = {'schema': f'codex.hia.ndu-{mode}-abi.v2', 'module': module, 'passed': False,
              'production_admission': False, 'whole_product_qualified': False,
              'typed_Rust_consumer_qualified': False, 'product_caller_proved': False,
              'original_Rust_differential_executed': False, 'original_Rust_processes_in_this_gate': 0,
              'reference_cases': 0, 'native_calls': 0, 'native_attempts': 0, 'malformed_cases': 0,
              'short_calls': 0, 'concurrent_calls': 0, 'chunked_sequences': 0, 'failed': 0, 'skipped': 0,
              'work_root': str(work), 'source_root': str(ROOT), 'reference_scope': 'shared-current-original-Rust',
              'limits': {'native_calls': abi.COUNTS[module], 'wall_seconds_required': 60,
                         'file_bytes': runtime.FSIZE_CAP, 'threads': 8, 'automatic_retries': 0}}
    bound, trace, reference, complete_build, error = {}, None, None, False, None
    try:
        bound = current_sources(module, qualification_paths, report)
        report['candidate'] = runtime.candidate_record(args.candidate_identity, args.candidate_identity_sha256)
        reference = originals.admit_reference(args.original_report, expected_sha256=args.original_report_sha256)
        abi.require(reference['report_value']['candidate'] == report['candidate'],
                    'shared original stage belongs to another candidate')
        report['original_reference'] = reference['report']
        report['original_dependency_report'] = reference['dependency_report']
        report['original_Rust_differential_executed'] = True
        source = ROOT / 'hia' / (module + '.hepta')
        if args.library_dir is not None:
            if module == 'ndu_aggregation':
                abi.require(args.symbol == 'f0', 'current-locked aggregation does not accept a symbol override')
            from test_network_host_abi import native_inputs, recheck_inputs
            directory = args.library_dir.resolve(strict=True)
            native_inputs(directory / 'network_host.so', ROOT / 'hia/network_host.hepta', args.build_profile, report)
            library = directory / ('libcodex_hia_' + module + '.so')
            build = json.loads((directory / 'build.json').read_bytes())
            component = build['modules'][module]
            abi.require(component['source_sha256'] == runtime.identity(source)['sha256']
                        and component['codex_link_abi']['library_sha256'] == runtime.identity(library)['sha256'],
                        'current complete build source/library differs')
            symbol, complete_build = 'codex_hia_' + module, True
            report['build_profile'] = 'current-locked'
            report['build_receipt'] = runtime.identity(directory / 'build.json')
            for path in ('hia/tests/test_network_host_abi.py', 'hia/tests/toolchain_identity.py'):
                info = runtime.identity(ROOT / path)
                bound[info['path']] = info
        else:
            library = (args.library if module == 'ndu_aggregation' else args.development_library).resolve(strict=True)
            symbol = args.symbol if module == 'ndu_aggregation' else args.development_symbol
            abi.require(symbol == 'f0', 'development component uses the exact f0 symbol')
            report['build_profile'] = 'development-component'
        report['symbol'] = symbol
        report['library'] = runtime.identity(library)
        bound[str(library)] = report['library']
        calls = abi.expected_calls(module, reference)
        report['call_plan'] = abi.plan_identity(calls)
        report['group_counts'] = abi.GROUP_COUNTS[module]
        trace = abi.CallTrace(work / 'native-calls.jsonl', symbol)
        probe = Probe(library, symbol, trace)
        sequence_rows, sequence_state = {}, {}
        actual_valid = {}
        for call in (item for item in calls if item['group'] != 'concurrent'):
            abi.require(time.monotonic() - started < 60, 'native gate deadline exhausted')
            if call['sequence'] is not None:
                case_id, chunk_index = call['sequence']
                proof = reference['sequences'][case_id]
                fixed = sequences.fixed_case(case_id)
                current = sequence_state.get(case_id, fixed.slots)
                chunk = proof.chunks[chunk_index]
                actual_source = inputs.aggregation_frame(current, fixed.updates[chunk.start:chunk.start + chunk.updates])
                abi.require(actual_source == call['source'], 'next native chunk does not carry actual verified state')
                call = {**call, 'source': actual_source}
            reply, observation = probe.call(call)
            if call['group'] == 'valid' and call['variant'] == 0:
                actual_valid[call['ordinal']] = reply
            if observation is not None:
                sequence_rows.setdefault(observation.case_id, []).append(observation)
                previous = sequence_state.get(observation.case_id, sequences.fixed_case(observation.case_id).slots)
                sequence_state[observation.case_id] = tuple(
                    (old[0], *struct.unpack_from('<Qq', observation.reply, 48 + 16 * index))
                    for index, old in enumerate(previous))
        parallel = [call for call in calls if call['group'] == 'concurrent']

        def concurrent(call):
            abi.require(time.monotonic() - started < 60, 'native concurrent deadline exhausted')
            probe.call(call)
            return call['tag']

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(concurrent, parallel))
        abi.require(outcomes == [call['tag'] for call in parallel], 'concurrent native selection differs')
        report['trace'] = trace.close()
        report['trace_admission'] = abi.read_trace(work / 'native-calls.jsonl', calls, symbol)
        rows = reference['ordinary'][mode]
        abi.require(set(actual_valid) == set(range(len(rows))), 'missing complete native ordinary output')
        expected_bytes = b''.join(struct.pack('<Q', len(row.reply)) + row.reply for row in rows)
        actual_bytes = b''.join(struct.pack('<Q', len(actual_valid[index])) + actual_valid[index] for index in range(len(rows)))
        abi.require(actual_bytes == expected_bytes, 'complete native result stream differs from original Rust')
        report['complete_outputs'] = {
            'original': runtime.write_bytes(work / 'original-output.bin', expected_bytes),
            'native': runtime.write_bytes(work / 'native-output.bin', actual_bytes)}
        comparisons = [sequences.compare_native_sequence(proof, tuple(sequence_rows[proof.case_id]), required_symbol=symbol)
                       for proof in reference['sequences']] if module == 'ndu_aggregation' else []
        report['whole_sequence_comparisons'] = comparisons
        report['sequence_observations'] = runtime.write_json(work / 'sequence-observations.json',
            [observation_json(row) for case_id in sorted(sequence_rows) for row in sequence_rows[case_id]])
        report.update(reference_cases=len(rows), malformed_cases=134 if module == 'ndu_aggregation' else 69,
                      short_calls=90 if module == 'ndu_aggregation' else 18, concurrent_calls=64,
                      chunked_sequences=len(comparisons), numerical_outputs_equal=True)
    except BaseException:
        error = traceback.format_exc()
    finally:
        errors = []
        if trace is not None:
            report['trace'] = trace.close()
            report['native_calls'] = trace.completed
            report['native_attempts'] = trace.attempts
        try:
            for row in bound.values():
                abi.require(runtime.check_identity(row) == row, 'retained NDU input changed')
            if reference is not None:
                after = originals.admit_reference(args.original_report, expected_sha256=args.original_report_sha256)
                abi.require(after['report'] == reference['report'], 'shared original evidence changed')
            if 'candidate' in report:
                abi.require(runtime.candidate_record(args.candidate_identity, args.candidate_identity_sha256)
                            == report['candidate'], 'current candidate identity changed')
            if complete_build:
                abi.require(recheck_inputs(report), 'complete native build inputs changed')
        except BaseException:
            errors.append(traceback.format_exc())
        report['retained_inputs'] = bound
        report['retained_inputs_unchanged'] = bool(bound) and not errors
        report['postflight_errors'] = errors
        report['passed'] = error is None and not errors and report['native_calls'] == abi.COUNTS[module]
        report['production_admission'] = report['passed'] and complete_build
        report['failed'] = 0 if report['passed'] else 1
        report['elapsed_seconds'] = time.monotonic() - started
        if error is not None:
            report['error'] = error
        runtime.write_json(report_path, report)
    print(json.dumps({'schema': report['schema'], 'passed': report['passed'], 'report': str(report_path)}), flush=True)
    return 0 if report['passed'] else 1
