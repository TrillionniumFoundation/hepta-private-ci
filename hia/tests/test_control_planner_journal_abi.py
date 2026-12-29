#!/usr/bin/env python3
"""Full original Journal corpus, both native exports and the actual current caller."""
import argparse, hashlib, json, sys
from pathlib import Path
from control_planner_journal_repo import HERE, command, run, track

def execute(spec, work, report):
    actual = report['journal_corpus']
    required = spec['contract']['corpus']
    for name in ('case_count', 'groups', 'modes', 'maximum_recipe_steps'):
        assert actual[name] == required[name], name
    for name in ('input', 'rows'):
        for field in ('bytes', 'sha256'):
            assert actual[name][field] == required[name][field], (name, field)
    assert actual['case_count'] == report['original_case_count'] == 3478
    assert report['journal_status_counts'] == spec['contract']['original_status_counts']
    assert report['journal_mode_counts'] == spec['contract']['original_mode_counts']
    assert report['maximum_actual_original_wire_bytes'] == 2658317
    assert report['journal_requests']['bytes'] == 25344674
    assert report['journal_requests']['sha256'] == '8b8baabb23648ad0dd353aec5cb569d31be8c2224e10226b0d0de1d848d9f6e1'
    assert report['journal_semantics']['bytes'] == 14058297
    assert report['journal_semantics']['sha256'] == '8f1082e1724524335978f8bf8089e1a814d54da1a7dda19565ec7b526e3b54d4'
    assert spec['expected'].stat().st_size == 39430795
    assert hashlib.sha256(spec['expected'].read_bytes()).hexdigest() == '586320dfa63853f0a17005b5410692d38e336b8a24185ebcb9db6e992d544e0a'
    probe_spec = dict(work=str(work / 'native-probe'), requests=report['journal_requests']['path'],
        semantics=report['journal_semantics']['path'], cases=actual['rows']['path'], libraries=spec['libraries'])
    path = work / 'native-probe-spec.json'
    path.write_text(json.dumps(probe_spec, sort_keys=True, indent=2) + '\n')
    track(report, path)
    command([sys.executable, '-B', HERE / 'control_planner_journal_native_probe.py', path],
        work, 'native-original-streams-and-boundaries', report, spec['env'], 60)
    probe_path = work / 'native-probe/receipt.json'
    probe = json.loads(probe_path.read_bytes())
    assert probe['passed'] and probe['verified_native_calls'] == probe['calls'] == 28304
    assert len(probe['exports']) == 2
    assert {row['symbol'] for row in probe['exports']} == {'f0', 'codex_hia_control_planner_journal'}
    for row in probe['exports']:
        assert row['counts']['calls'] == 14152
        for group in ('original-exact', 'original-tails', 'all-case-short-output', 'all-case-short-workspace'):
            assert row['counts'][group] == 3478
        assert row['counts']['declared-extent'] == 9
        assert row['counts']['actual-extent'] == 3
    assert len(probe['actual_semantic_streams']) == 2
    for row in probe['actual_semantic_streams']:
        observed = track(report, Path(row['path']))
        assert observed['bytes'] == row['bytes'] == report['journal_semantics']['bytes']
        assert observed['sha256'] == row['sha256'] == report['journal_semantics']['sha256']
        assert Path(row['path']).read_bytes() == Path(report['journal_semantics']['path']).read_bytes()
    for row in probe['evidence'].values():
        observed = track(report, Path(row['path']))
        assert (observed['bytes'], observed['sha256']) == (row['bytes'], row['sha256'])
    report.update(native_probe_receipt=track(report, probe_path), native_exports=probe['exports'],
        native_call_total=28304, verified_native_calls=28304,
        native_calls=probe['calls'],
        native_calls_by_symbol={row['symbol']: row['counts']['calls'] for row in probe['exports']},
        raw_abi_passed=True, machine_code_execution=True, original_rust_oracle_executed=True,
        full_original_result_stream_bytes=39430795,
        declared_extent_cases_are_not_huge_object_execution=True,
        actual_large_original_reopen_bytes=2658317,
        source_immutable=True, output_tail_preserved=True,
        original_scope='All 3478 complete original recipes and all sixteen original statuses; all four modes, '
        'full4095/4096 boundaries, replay, revocation, error priority, every unknown kind byte, '
        'whole serialized inputs and both original optimization profiles. All 28304 original native calls '
        'and their before/after guarded buffers are retained. File durability and activation remain separate.')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--library-dir', type=Path, required=True)
    parser.add_argument('--build-profile', choices=('current-locked',), required=True)
    parser.add_argument('--rustc', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--require-sha2-custody', action='store_true')
    run(parser.parse_args(), execute)

if __name__ == '__main__':
    main()
