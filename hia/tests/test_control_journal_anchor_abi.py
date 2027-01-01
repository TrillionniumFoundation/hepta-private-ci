#!/usr/bin/env python3
"""Complete original anchor cases, two actual HIA exports and four current profiles."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from control_journal_anchor_repo import HERE, command, run, track


def execute(spec, work, report):
    actual = report['corpus']
    required = spec['contract']['corpus']
    for name in ('case_count', 'groups', 'maximum_recipe_bytes', 'maximum_actual_wire_bytes'):
        assert actual[name] == required[name], name
    for name in ('input', 'rows'):
        for field in ('bytes', 'sha256'):
            assert actual[name][field] == required[name][field], (name, field)
    assert actual['case_count'] == report['original_case_count'] == 38822
    assert report['status_counts'] == spec['contract']['original_status_counts']
    assert report['mode_counts'] == spec['contract']['original_mode_counts']
    for name in ('requests', 'results'):
        for field in ('bytes', 'sha256'):
            assert report[name][field] == spec['contract']['original_streams'][name][field]
    expected = spec['contract']['original_streams']['full_results']
    assert spec['expected'].stat().st_size == expected['bytes'] == 38822 * 664
    assert hashlib.sha256(spec['expected'].read_bytes()).hexdigest() == expected['sha256']
    probe_spec = dict(work=str(work / 'native-probe'), requests=report['requests']['path'],
        results=report['results']['path'], cases=actual['rows']['path'], libraries=spec['libraries'])
    path = work / 'native-probe-spec.json'
    path.write_text(json.dumps(probe_spec, sort_keys=True, indent=2) + '\n')
    track(report, path)
    command([sys.executable, '-B', HERE / 'control_journal_anchor_native_probe.py', path],
        work, 'native-original-streams-and-boundaries', report, spec['env'], 60)
    probe_path = work / 'native-probe/receipt.json'
    probe = json.loads(probe_path.read_bytes())
    assert probe['passed'] and probe['calls'] == 239232
    assert len(probe['exports']) == 2
    assert {row['symbol'] for row in probe['exports']} == {'f0', 'codex_hia_control_journal_anchor'}
    for row in probe['exports']:
        assert row['counts']['calls'] == 119616
        for group in ('original-exact', 'original-tails', 'all-case-short-output'):
            assert row['counts'][group] == 38822
        assert row['counts']['declared-extent'] == 9
        assert row['counts']['actual-extent'] == 2
    assert len(probe['native_result_streams']) == 2
    expected_paths = {str(work / 'native-probe' / (symbol + '-full-results.bin'))
        for symbol in ('f0', 'codex_hia_control_journal_anchor')}
    assert {row['path'] for row in probe['native_result_streams']} == expected_paths
    for row in probe['native_result_streams']:
        observed = track(report, Path(row['path']))
        assert observed['bytes'] == row['bytes'] == report['results']['bytes'] == 38822 * 440
        assert observed['sha256'] == row['sha256'] == report['results']['sha256']
        assert Path(row['path']).read_bytes() == Path(report['results']['path']).read_bytes()
    report.update(native_probe_receipt=track(report, probe_path), native_exports=probe['exports'],
        retained_native_result_streams=probe['native_result_streams'],
        native_call_total=239232, verified_native_calls=239232, native_calls=239232,
        native_calls_by_symbol={row['symbol']: row['counts']['calls'] for row in probe['exports']},
        raw_abi_passed=True, machine_code_execution=True, original_rust_oracle_executed=True,
        full_original_result_stream_bytes=expected['bytes'],
        declared_extent_cases_are_not_huge_object_execution=True,
        actual_original_wrong_length_slices_through_bytes=1048576,
        source_immutable=True, workspace_immutable=True, output_tail_preserved=True,
        original_scope='All 38822 original anchor recipes, four modes and four statuses in both original '
        'optimization profiles; full-width sequences, all digest-byte values, exact codec bytes, '
        'conflict-before-regression precedence, state preservation and actual wrong-length slices through 1 MiB.')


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
