#!/usr/bin/env python3
"""Write one complete O0/O3 original reference for both NDU native ABI gates.

Four Rust compilations and six original processes run once. Each native gate
later reads this evidence independently; neither inherits the other's result.
"""

import argparse
import json
import os
from pathlib import Path
import struct
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ndu_original_evidence as evidence
import ndu_reference_report as reports
import ndu_aggregation_sequence_reader as sequences
import ndu_original_inputs as inputs
import ndu_original_runtime as runtime


SCHEMA = reports.REFERENCE_SCHEMA


def compiler_artifact(path, role):
    info, raw = runtime.identity(path, collect=True)
    runtime.require(len(raw) > 64, 'empty original compiler output')
    if role == 'types':
        runtime.require(raw.startswith(b'!<arch>\n'), 'original types are not an actual rlib archive')
    else:
        runtime.require(raw[:6] == b'\x7fELF\x02\x01'
                        and struct.unpack_from('<H', raw, 16)[0] in (2, 3)
                        and struct.unpack_from('<H', raw, 18)[0] == 62
                        and struct.unpack_from('<Q', raw, 24)[0] != 0
                        and os.access(path, os.X_OK), 'original oracle is not an x86-64 ELF executable')
    return info


def corpus(output):
    streams, indexes = inputs.build_input_streams()
    folder = output / 'corpus'
    folder.mkdir(mode=0o700)
    rows = {}
    filenames = {'aggregation': 'aggregation-valid.bin', 'preference': 'preference-valid.bin',
                 'aggregation-sequence': 'aggregation-sequence.bin'}
    for name, raw in streams.items():
        runtime.write_bytes(folder / name, raw)
    for mode, filename in filenames.items():
        index = None if mode == 'aggregation-sequence' else indexes[filename]
        records = evidence.parse_inputs(mode, streams[filename], index)
        rows[mode] = {'identity': runtime.identity(folder / filename), 'records': index,
                      'record_count': len(records)}
    runtime.write_json(folder / 'input-index.json', indexes)
    return rows, runtime.snapshot(folder)


def run(args):
    began = time.monotonic()
    output = args.output.absolute()
    runtime.require(output.name == 'ndu-original-reference' and not output.is_relative_to(runtime.ROOT),
                    'shared original writer requires its new private output owner')
    runtime.no_link_parents(output)
    output.mkdir(mode=0o700, exist_ok=False)
    (output / 'logs').mkdir(mode=0o700)
    report_path = args.report.absolute()
    runtime.require(not report_path.exists(), 'new original-reference report required')
    environment, limits = os.environ.copy(), runtime.resource_snapshot()
    result = {'schema': SCHEMA, 'passed': False, 'status': 'failed', 'checks': 0,
              'output_root': str(output), 'target': runtime.TARGET, 'commands': [],
              'Cargo_commands': 0, 'Rust_compiler_commands': 0, 'original_Rust_processes': 0,
              'native_calls': 0, 'consumer_calls': 0, 'automatic_retries': 0,
              'historical_success_transferred': False, 'numeric_expectations_computed_in_Python': False,
              'whole_product_qualified': False,
              'SDK_linker_loader_and_Python_runtime_fully_qualified': False,
              'limits': {'compile_commands': 4, 'original_processes': 6, 'each_wall_seconds': 60,
                         'each_CPU_seconds': 60, 'each_output_bytes': runtime.FSIZE_CAP,
                         'child_deadline_seconds': 600, 'outer_wall_seconds_required': 610,
                         'SIGKILL_reap_seconds': 5}}
    admitted, tools_before, dependency_info = None, None, None
    artifacts, actual_streams = {}, {}
    try:
        result['environment_before'] = runtime.environment_identity(environment)
        result['candidate'] = runtime.candidate_record(args.candidate_identity, args.candidate_identity_sha256)
        result['source_helpers_before'] = reports.source_helpers()
        admitted = runtime.fixture_inputs()
        result['fixture_before'] = admitted
        tools_before = runtime.tool_snapshot(args.rustc, include_cargo=False)
        result['toolchain_before'] = tools_before
        dependency_info, dependency = reports.admit_dependencies(args.dependency_report)
        runtime.require(dependency_info['sha256'] == args.dependency_report_sha256,
                        'shared dependency input is not the admitted actual report')
        result['dependency_report'] = dependency_info
        runtime.require(dependency['candidate'] == result['candidate'],
                        'dependency stage belongs to another candidate')
        runtime.require(reports.info_equal(tools_before['tools']['rustc'],
                                           dependency['toolchain_before']['tools']['rustc']),
                        'original reference and dependencies use different compilers')
        result['private_source_before'] = runtime.restore_source(output / 'source', admitted)
        result['corpus_streams'], result['corpus_before'] = corpus(output)
        for profile in ('O0', 'O3'):
            (output / profile / 'types').mkdir(mode=0o700, parents=True)
            for kind in ('types', 'oracle'):
                name = profile + '-' + kind
                argv = reports.compiler_argv(tools_before['tools']['rustc']['path'], output,
                                              dependency['output_root'], dependency['actual_sha2_rlib']['path'],
                                              profile, kind)
                runtime.run_command(argv, name, cwd=output / 'source', environment=environment,
                                    logs=output / 'logs', stdin_path=None, started=began, deadline=600,
                                    commands=result['commands'])
                artifact_path = output / profile / ('types/libcodex_hepta_types.rlib' if kind == 'types' else 'original-oracle')
                artifacts[name] = compiler_artifact(artifact_path, kind)
            for mode in reports.MODES:
                name = profile + '-' + mode
                runtime.check_identity(artifacts[profile + '-oracle'])
                stdin = result['corpus_streams'][mode]['identity']['path']
                stdout = runtime.run_command([str(output / profile / 'original-oracle'), mode], name,
                                             cwd=output / 'source', environment=environment, logs=output / 'logs',
                                             stdin_path=stdin, started=began, deadline=600, commands=result['commands'])
                command = result['commands'][-1]
                runtime.require(command['stderr']['bytes'] == 0, 'original process stderr is not empty')
                actual_streams[name] = runtime.identity(stdout)
        result['compiled_artifacts_before'] = artifacts
        result['actual_streams_before'] = actual_streams
        parsed, proofs = {}, None
        for mode in reports.MODES:
            stream_row = result['corpus_streams'][mode]
            _, raw_input = runtime.check_identity(stream_row['identity'], collect=True)
            records = evidence.parse_inputs(mode, raw_input, stream_row['records'])
            raws = [runtime.check_identity(actual_streams[profile + '-' + mode], collect=True)[1]
                    for profile in ('O0', 'O3')]
            parsed[mode] = evidence.compare_profile_records(mode, records, *raws)
            if mode == 'aggregation-sequence':
                proofs = sequences.compare_original_profiles(*raws)
        runtime.require(proofs is not None and len(proofs) == 3, 'missing complete original sequence proofs')
        index = evidence.reference_index(parsed, proofs, result['corpus_streams'], actual_streams)
        result['reference_index'] = runtime.write_json(output / 'reference-index.json', index)
        result['complete_original_frames_per_profile'] = 1157
        result['whole_sequence_lengths'] = [proof.updates for proof in proofs]
        result['passed'] = True
    except BaseException:
        result['error'] = traceback.format_exc()
    finally:
        result['Rust_compiler_commands'] = sum(row['started'] for row in result['commands']
                                               if row['name'].endswith(('-types', '-oracle')))
        result['original_Rust_processes'] = sum(row['started'] for row in result['commands']
                                                if not row['name'].endswith(('-types', '-oracle')))
        errors = []
        try:
            result['source_helpers_after'] = reports.source_helpers()
            runtime.require(result.get('source_helpers_before') == result['source_helpers_after'], 'original helpers changed')
            result['fixture_after'] = runtime.fixture_inputs()
            runtime.require(admitted == result['fixture_after'], 'frozen original fixture changed')
            if tools_before is not None:
                result['toolchain_after'] = runtime.tool_snapshot(args.rustc, include_cargo=False)
                runtime.require(result['toolchain_after'] == tools_before, 'original toolchain changed')
            if 'private_source_before' in result:
                result['private_source_after'] = runtime.snapshot(output / 'source')
                runtime.require(result['private_source_before'] == result['private_source_after'], 'private original source changed')
            if 'corpus_before' in result:
                result['corpus_after'] = runtime.snapshot(output / 'corpus')
                runtime.require(result['corpus_before'] == result['corpus_after'], 'original input corpus changed')
            result['compiled_artifacts_after'] = {name: runtime.check_identity(row) for name, row in artifacts.items()}
            result['actual_streams_after'] = {name: runtime.check_identity(row) for name, row in actual_streams.items()}
            runtime.require(result['compiled_artifacts_after'] == artifacts
                            and result['actual_streams_after'] == actual_streams, 'original artifacts/streams changed')
            if dependency_info is not None:
                current_info, _ = reports.admit_dependencies(args.dependency_report)
                runtime.require(current_info == dependency_info, 'shared dependency evidence changed')
            result['environment_after'] = runtime.environment_identity(os.environ)
            if 'candidate' in result:
                runtime.require(runtime.candidate_record(args.candidate_identity, args.candidate_identity_sha256)
                                == result['candidate'], 'current candidate identity changed')
            runtime.require(result['environment_after'] == result.get('environment_before')
                            and runtime.resource_snapshot() == limits, 'parent environment/resource limits changed')
        except BaseException:
            errors.append(traceback.format_exc())
        result['postflight_errors'] = errors
        result['inputs_unchanged'] = not errors
        result['passed'] = (result['passed'] and not errors and result['Rust_compiler_commands'] == 4
                            and result['original_Rust_processes'] == 6)
        result['status'] = 'passed' if result['passed'] else 'failed'
        result['checks'] = 5 if result['passed'] else 0
        result['elapsed_seconds'] = time.monotonic() - began
        runtime.write_json(report_path, result)
    print(json.dumps({'schema': SCHEMA, 'status': result['status'], 'report': str(report_path)}), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--rustc', type=Path, required=True)
    parser.add_argument('--dependency-report', type=Path, required=True)
    parser.add_argument('--dependency-report-sha256', required=True)
    parser.add_argument('--candidate-identity', type=Path, required=True)
    parser.add_argument('--candidate-identity-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    arguments = parser.parse_args()
    runtime.install_cancellation()
    raise SystemExit(run(arguments))
