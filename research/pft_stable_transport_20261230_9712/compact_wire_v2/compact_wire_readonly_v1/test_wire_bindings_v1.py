"""Single minimal synthetic qualification; old numerical/core tests are not imported."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
from unittest.mock import patch
import wire_bindings as b
import wire_operations as op
import run_wire_instance as run
from synthetic_wire_fixture import fixture, record

RESULT = {'schema': 'hepta.compact-wire.binding-qualification.v1', 'status': 'running',
          'cases': [], 'actual_private_JSON_reads': 0, 'actual_NPZ_reads': 0,
          'actual_codec_instance_runs': 0, 'old_codec_test_runs': 0, 'old_ledger_test_runs': 0,
          'model_forwards': 0, 'optimizer_calls': 0, 'candidate_constructions': 0,
          'physical_network_experiments': 0, 'genuine_CLI_calls': [], 'synthetic_runs': []}


def expect_reject(function, error=Exception):
    try:
        function()
    except error:
        return
    raise AssertionError('expected rejection did not occur')


def named(name, function):
    row = {'name': name, 'passed': False}
    RESULT['cases'].append(row)
    started, cpu = time.perf_counter(), time.process_time()
    try:
        function()
        row['passed'] = True
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
    finally:
        row.update(wall_seconds=time.perf_counter() - started,
                   self_cpu_seconds=time.process_time() - cpu)


def run_cases(root):
    def new(name):
        profile, docs = fixture(root / (name + '_input'))
        out = root / (name + '_output')
        out.mkdir()
        return profile, docs, out, run.initial_result()

    def valid_contracts():
        p, d, _, _ = new('valid')
        assert b.metadata_contract(d, p) == d['context']
        messages, initial, expected = b.document_contract(d, p, d['context'])
        assert len(messages) == 5 and not initial['additions'] and set(expected) == {'full', 'withdrawn'}
    named('synthetic_metadata_and_document_contracts', valid_contracts)

    def precheck():
        p, d, out, r = new('precheck')
        p['records']['context']['sha256'] = 'f' * 64
        with patch.object(op, 'convert_and_apply', side_effect=AssertionError('must not run')):
            run.execute_profile(p, {}, out, r)
        assert r['status'] == 'failed' and 'context' in r['binding_errors_before']
        assert not r['private_binding_reads_started'] and r['private_JSON_parse_attempts'] == 0
        assert r['experiment_attempts'] == 0 and len(r['bindings_not_read']) == 4
        RESULT['synthetic_runs'].append(r)
    named('wrong_source_hash_before_private_reads', precheck)

    def metadata_mutants():
        p, d, out, r = new('meta_mutants')
        bad = deepcopy(d)
        bad['prior_seal']['files'][1]['sha256'] = 'f' * 64
        expect_reject(lambda: b.metadata_contract(bad, p), b.BindingError)
        for role, key, value in (('prior_operator', 'child_terminal_received', False),
                                 ('prior_public', 'freeze_sha256', 'f' * 64),
                                 ('context', 'domain', [['-1', '1'], ['1', '1']]),
                                 ('prior_input_profile', 'dimensions', {})):
            bad = deepcopy(d); bad[role][key] = value
            expect_reject(lambda: b.metadata_contract(bad, p), b.BindingError)
        bad = deepcopy(d)['prior_seal']
        bad['status'] = 'failed'
        seal_data = b.canonical_json(bad) + b'\n'
        path = Path(p['records']['prior_seal']['path']); path.write_bytes(seal_data)
        p['records']['prior_seal'] = record(path, seal_data)
        with patch.object(op, 'convert_and_apply', side_effect=AssertionError('must not run')):
            run.execute_profile(p, {}, out, r)
        assert r['status'] == 'failed' and r['private_JSON_parse_attempts'] == 0
        assert not r['private_binding_reads_started']
        RESULT['synthetic_runs'].append(r)
    named('seal_operator_context_and_geometry_mismatch', metadata_mutants)

    def document_mutants():
        p, d, _, _ = new('doc_mutants')
        bad = deepcopy(d); bad['forward_input']['operations'][4] = bad['forward_input']['operations'][1]
        expect_reject(lambda: b.document_contract(bad, p, d['context']), b.BindingError)
        bad = deepcopy(d); bad['withdrawal_input']['operations'][0]['message']['payload']['tag'] = 'other'
        expect_reject(lambda: b.document_contract(bad, p, d['context']), b.BindingError)
        bad = deepcopy(d); bad['forward_output']['final_state_sha256'] = 'f' * 64
        expect_reject(lambda: b.document_contract(bad, p, d['context']), b.BindingError)
        bad = deepcopy(d); bad['withdrawal_input']['initial_state']['visible'] = []
        expect_reject(lambda: b.document_contract(bad, p, d['context']), b.BindingError)
    named('sealed_replay_withdrawal_state_mismatch', document_mutants)

    def npz_forbidden():
        r = run.initial_result()
        records = {'x': {'path': str(root / 'never.NPZ'), 'bytes': 0, 'sha256': '0' * 64}}
        with patch.object(Path, 'open', side_effect=AssertionError('path must not open')):
            expect_reject(lambda: b.scan(records, r), b.BindingError)
        assert r['file_reads_attempted'] == 0
    named('NPZ_path_rejected_before_open', npz_forbidden)

    def aliases():
        p = root / 'alias.txt'; p.write_bytes(b'synthetic')
        row = record(p, p.read_bytes()); r = run.initial_result()
        found, _, errors = b.scan({'a': row, 'b': dict(row)}, r)
        assert not errors and len(found) == 2 and r['file_reads_attempted'] == r['file_reads_completed'] == 1
        bad = dict(row); bad['sha256'] = 'f' * 64
        expect_reject(lambda: b.verify_records({'a': row, 'b': bad}), b.BindingError)
    named('aliases_count_once_and_conflicts_reject', aliases)

    def symlink():
        source = root / 'symlink_source.txt'; source.write_bytes(b'fixture')
        link = root / 'symlink_link.txt'; link.symlink_to(source)
        r = run.initial_result(); found, _, errors = b.scan({'link': record(link, b'fixture')}, r)
        assert errors and not found and r['file_reads_attempted'] == 1 and r['file_reads_completed'] == 0
    named('symlink_input_rejected', symlink)

    def stub_success():
        p, _, out, r = new('stub')
        with patch.object(op, 'convert_and_apply', return_value={}) as callback:
            run.execute_profile(p, {}, out, r)
            assert callback.call_count == 1
        assert r['status'] == 'passed' and r['bound_bytes_unchanged']
        assert r['private_JSON_parse_attempts'] == r['private_JSON_parse_completions'] == 4
        assert r['file_reads_attempted'] == r['file_reads_completed'] == 22
        assert r['experiment_attempts'] == r['experiment_completions'] == 1 and not r['api_calls']
        r['qualification_scope'] = 'synthetic provenance with mocked experiment'
        RESULT['synthetic_runs'].append(r)
    named('synthetic_full_provenance_no_numerical_work', stub_success)

    def partial_failure():
        p, _, out, r = new('partial')
        def experiment(*args):
            state = args[-1]
            op.call_api(state, 'mock_API', 'success', lambda trace: trace.update(work={'steps': 1}))
            def fail(trace):
                trace.update(work={'steps': 2}, status='running')
                raise RuntimeError('synthetic late API failure')
            op.call_api(state, 'mock_API', 'failure', fail)
        with patch.object(op, 'convert_and_apply', side_effect=experiment):
            run.execute_profile(p, {}, out, r)
        assert r['status'] == 'failed' and r['bound_bytes_unchanged']
        assert r['experiment_attempts'] == 1 and r['experiment_completions'] == 0
        assert r['api_counts']['mock_API'] == {'attempted': 2, 'completed': 1}
        assert r['api_calls'][-1]['trace']['work']['steps'] == 2
        assert all(x['wall_seconds'] >= 0 and x['self_cpu_seconds'] >= 0 for x in r['api_calls'])
        RESULT['synthetic_runs'].append(r)
    named('late_API_failure_keeps_partial_counts_and_cost', partial_failure)

    def final_missing():
        p, _, out, r = new('final_missing')
        extra = {}
        for name in ('a', 'b'):
            path = root / ('final_source_' + name + '.txt'); path.write_bytes(name.encode())
            extra['source:' + name] = record(path, name.encode())
        def experiment(*args):
            for row in extra.values():
                Path(row['path']).unlink()
        with patch.object(op, 'convert_and_apply', side_effect=experiment):
            run.execute_profile(p, extra, out, r)
        assert r['status'] == 'failed' and not r['bound_bytes_unchanged']
        assert set(r['binding_errors_after']) == {'source:a', 'source:b'}
        assert len(r['bindings_after']) == 11 and r['file_reads_attempted'] == 26 and r['file_reads_completed'] == 24
        assert r['experiment_completions'] == 1
        RESULT['synthetic_runs'].append(r)
    named('two_final_missing_sources_both_recorded', final_missing)

    def exclusive():
        out = root / 'exclusive'; out.mkdir()
        r = run.initial_result()
        op.write_private(out, 'existing.bin', b'first', r)
        expect_reject(lambda: op.write_private(out, 'existing.bin', b'second', r), FileExistsError)
        assert (out / 'existing.bin').read_bytes() == b'first'
        assert sum(x['completed'] for x in r['artifacts']) == 1 and len(r['artifacts']) == 2
        with patch.object(run, 'bootstrap', side_effect=AssertionError('existing output must reject before read')):
            expect_reject(lambda: run.main(['--freeze', str(root / 'not_read.json'),
                '--freeze-sha256', '0' * 64, '--out', str(out)]), FileExistsError)
    named('exclusive_files_and_run_directory_preserved', exclusive)

    def fixed_plan():
        out = root / 'mock_plan'; out.mkdir()
        r = run.initial_result()
        wires = [{'kind': 'add', 'index': i} for i in range(4)] + [{'kind': 'remove', 'index': 1}]
        def wire_state(state):
            return {'additions': list(state[0]), 'tombstones': list(state[1])}
        def state_hash(state):
            return b.digest(b.canonical_json(wire_state(state)))
        def traced(trace, answer):
            trace.update(api='synthetic_mock', status='completed', completed=True)
            return answer
        def fake_apply(state, message, trace):
            adds, removes = state
            if message['kind'] == 'add':
                adds = tuple(sorted(set(adds) | {message['index']}))
            else:
                removes = tuple(sorted(set(removes) | {message['index']}))
            return traced(trace, (adds, removes))
        replacements = {
            'parse_context': lambda data, trace: traced(trace, {'fixture': True}),
            'restore_message': lambda wire, context, trace: traced(trace, wire),
            'encode_message': lambda context, message, trace: traced(trace, b.canonical_json(message)),
            'decode_message': lambda context, packet, trace: traced(trace, b.strict_json(packet)),
            'message_wire': lambda message: message,
            'restore_state': lambda wire, expected_context, trace: traced(trace, ((), ())),
            'apply': fake_apply, 'state_wire': wire_state, 'state_digest': state_hash}
        with ExitStack() as stack:
            for name, function in replacements.items():
                stack.enter_context(patch.object(op, name, function))
            op.convert_and_apply({'fixture': True}, wires, {}, {
                'full': state_hash(((0, 1, 2, 3), ())),
                'withdrawn': state_hash(((0, 1, 2, 3), (1,)))},
                {'original_four_message_bytes': 1000, 'original_C_D_array_bytes': 64}, out, r)
        expected = {'context_parse': 1, 'legacy_message_restore': 5, 'binary_encode': 5,
                    'binary_decode_rebuild': 5, 'initial_state_restore': 1, 'ledger_apply': 12}
        assert all(r['api_counts'][key] == {'attempted': n, 'completed': n} for key, n in expected.items())
        assert len(r['comparisons']) == 13 and r['all_exact_comparisons_passed']
        assert sum(len(v) for v in r['transition_events'].values()) == 12
        assert len(r['artifacts']) == 8
        r['qualification_scope'] = 'mocked conversion and ledger APIs; not a codec data/compression result'
        RESULT['synthetic_runs'].append(r)
    named('mock_fixed_five_conversions_twelve_transitions', fixed_plan)

    def profile_guard():
        p, _, _, _ = new('profile_guard')
        expect_reject(lambda: run.validate_actual_profile(p), b.BindingError)
        p.update(kind='actual-wire-readonly', dimensions={'constraints': 42, 'feature': 768, 'selected': 764},
                 rows=list(range(4, 768)), shards=[[0, 11], [11, 22], [22, 32], [32, 42]],
                 original_four_message_bytes=613283, original_C_D_array_bytes=513408,
                 prior_binding_keys=117, prior_distinct_paths=114)
        run.validate_actual_profile(p)
        for key, value in (('rows', [4]), ('original_C_D_array_bytes', 0),
                           ('prior_binding_keys', 114), ('shards', [[0, 42]])):
            bad = deepcopy(p); bad[key] = value
            expect_reject(lambda: run.validate_actual_profile(bad), b.BindingError)
    named('actual_entry_rejects_synthetic_and_changed_scope', profile_guard)

    def launch(label, script, freeze, expected):
        out = root / (label + '_cli')
        row = {'label': label, 'attempted': True, 'completed': False}
        RESULT['genuine_CLI_calls'].append(row)
        started = time.perf_counter()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        try:
            child = subprocess.run([sys.executable, str(script), '--freeze', str(freeze),
                '--freeze-sha256', expected, '--out', str(out)], capture_output=True, text=True,
                timeout=15, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
            row.update(completed=True, exit_code=child.returncode, stdout=child.stdout, stderr=child.stderr)
            assert child.returncode == 1
        finally:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            row.update(wall_seconds=time.perf_counter() - started,
                       child_CPU_seconds=after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                       cumulative_child_peak_rss_kib=after.ru_maxrss)
        return out

    def bad_freeze_CLI():
        path = root / 'wrong_freeze.json'; path.write_bytes(b'{}\n')
        out = launch('wrong_freeze', Path(run.__file__), path, 'f' * 64)
        result = json.loads((out / 'WIRE_PUBLIC_RESULTS.json').read_text())
        assert result['status'] == 'failed' and result['private_JSON_parse_attempts'] == 0
        assert result['experiment_attempts'] == 0 and result['error'] == 'freeze identity mismatch'
    named('genuine_runner_CLI_wrong_freeze_fail_closed', bad_freeze_CLI)

    def synthetic_profile_CLI():
        p, _, _, _ = new('cli_profile')
        path = root / 'SYNTHETIC_INPUT_BINDINGS.json'
        data = b.canonical_json(p) + b'\n'; path.write_bytes(data)
        files = {'WIRE_INPUT_BINDINGS_V1.json': record(path, data)}
        for index, name in enumerate(sorted(run.active_source_paths())):
            source = Path(name)
            files['active:' + str(index)] = record(source, source.read_bytes())
        frozen = {'schema': 'hepta.compact-wire.readonly-freeze.v1', 'qualification': {'passed': True},
                  'planned_actual_runs': 1, 'planned_NPZ_reads': 0, 'files': files}
        freeze_path = root / 'SYNTHETIC_FREEZE.json'
        freeze_data = b.canonical_json(frozen) + b'\n'; freeze_path.write_bytes(freeze_data)
        out = launch('synthetic_profile', Path(run.__file__), freeze_path, b.digest(freeze_data))
        result = json.loads((out / 'WIRE_PUBLIC_RESULTS.json').read_text())
        assert result['status'] == 'failed' and result['error'] == 'actual profile required'
        assert result['private_JSON_parse_attempts'] == result['experiment_attempts'] == 0
        assert result['freeze_unchanged'] is True
    named('genuine_runner_CLI_synthetic_profile_rejected', synthetic_profile_CLI)

    def bad_operator_CLI():
        path = root / 'operator_wrong_freeze.json'; path.write_bytes(b'{}\n')
        out = launch('wrong_operator', Path(run.__file__).with_name('run_wire_operator.py'), path, 'f' * 64)
        result = json.loads((out / 'WIRE_OPERATOR_RECEIPT.json').read_text())
        assert result['status'] == 'failed' and not result['child_attempted']
        assert not result['child_started'] and not result['child_terminal_received']
    named('genuine_operator_CLI_no_child_on_wrong_freeze', bad_operator_CLI)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    run_cases(args.out)
    RESULT['named_cases'] = len(RESULT['cases'])
    RESULT['named_passed'] = sum(x['passed'] for x in RESULT['cases'])
    RESULT['status'] = 'passed' if RESULT['named_cases'] == RESULT['named_passed'] == 16 else 'failed'
    RESULT['cost'] = {'self_wall_seconds': time.perf_counter() - started,
                      'self_CPU_seconds': time.process_time() - cpu,
                      'self_peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      'scope': 'sixteen synthetic binding/orchestration cases including three rejected CLIs; no actual message reads'}
    data = json.dumps(RESULT, sort_keys=True, indent=2, allow_nan=False).encode() + b'\n'
    with (args.out / 'RESULTS.json').open('xb') as handle:
        handle.write(data)
    print(json.dumps({'status': RESULT['status'], 'passed': RESULT['named_passed'],
                      'cases': RESULT['named_cases'], 'bytes': len(data), 'sha256': b.digest(data)}))
    return 0 if RESULT['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
