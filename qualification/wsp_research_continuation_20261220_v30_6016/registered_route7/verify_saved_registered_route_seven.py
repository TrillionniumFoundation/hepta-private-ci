"""Verify existing seven-case receipts/ZIP bytes only; no target imports."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

BASE = Path(__file__).resolve().parent
PREP = BASE / 'phase_sink_registered_route_functional_preparation_v1'
EXEC = BASE / 'phase_sink_registered_route_functional_execution_v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    ready_raw = (PREP / 'READY.json').read_bytes()
    assert sha(ready_raw) == 'df96673ef1ebb0373386bcd968a99782d305f1e744321941dd6793cdf756fd4f'
    ready = json.loads(ready_raw)
    for row in ready['files']:
        raw = (PREP / row['name']).read_bytes()
        assert len(raw) == row['bytes'] and sha(raw) == row['sha256']
    protocol = json.loads((PREP / 'PROTOCOL_FROZEN.json').read_bytes())
    expected = protocol['cases']
    assert len(expected) == 7
    approval = (BASE / 'phase_sink_registered_route_ROOT_REVIEW.json').read_bytes()
    assert sha(approval) == '8bbfbb97b91c5126f6e58407a60830d592c9d9a55501222315828b6dd33c8dd8'
    with (EXEC / 'ROOT_REVIEW_ORIGINAL.json').open('xb') as stream:
        stream.write(approval)
    receipt = json.loads((EXEC / 'EXECUTION_RECEIPT.json').read_bytes())
    for row in receipt['artifacts']:
        raw = (EXEC / row['name']).read_bytes()
        assert len(raw) == row['bytes'] and sha(raw) == row['sha256']
    assert receipt['child_launch_attempts'] == 1 and receipt['child_returncode'] == 0
    assert receipt['child_exit_observed'] and not receipt['timeout']
    assert receipt['launch_error'] is None and receipt['parent_error'] is None
    assert receipt['source_pins_before'] and receipt['source_pins_after']
    assert receipt['old_15_7_6_11_cases_repeated'] == receipt['scientific_code_executions'] == 0
    tool = json.loads((EXEC / 'PARENT_TOOL_TERMINAL.json').read_bytes())
    assert tool['exit_code'] == 0 and json.loads(tool['output']) == receipt
    result = json.loads((EXEC / 'RESULT.json').read_bytes())
    assert json.loads((EXEC / 'stdout.txt').read_bytes()) == result
    assert result['successful'] and result['cases_started'] == result['expected_cases'] == 7
    assert result['case_statuses'] == {name: 'passed' for name in expected}
    assert result['failure_count'] == result['error_count'] == 0
    assert not result['real_sdk_initialized']
    assert result['real_network_or_account_calls'] == result['scientific_code_executions'] == 0
    assert result['old_15_7_6_11_tests_executed'] == 0
    events = [json.loads(line) for line in (EXEC / 'CASE_ACTIVITY.jsonl').read_bytes().splitlines()]
    assert len(events) == 21
    total_files, total_bytes, fixture_rows = 0, 0, []
    for index, name in enumerate(expected):
        group = events[3*index:3*index+3]
        assert all(row['case'] == name for row in group)
        assert [row['transition'] for row in group] == ['STARTED', 'FIXTURE_RETAINED', 'TERMINAL']
        assert group[-1]['status'] == 'passed'
        path = EXEC / 'retained_fixtures' / (name + '.zip')
        raw = path.read_bytes()
        assert len(raw) == group[1]['bytes'] and sha(raw) == group[1]['sha256']
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            assert len(names) == len(set(names))
            assert all(not PurePosixPath(x).is_absolute() and '..' not in PurePosixPath(x).parts for x in names)
            manifest = json.loads(archive.read('SYNTHETIC_FIXTURE_MANIFEST.json'))
            assert manifest['synthetic_fixture_only'] and manifest['case'] == name
            assert set(names) == {row['name'] for row in manifest['files']} | {'SYNTHETIC_FIXTURE_MANIFEST.json'}
            count = 0
            for row in manifest['files']:
                value = archive.read(row['name'])
                assert len(value) == row['bytes'] and sha(value) == row['sha256']
                count += len(value)
            assert count == manifest['total_bytes'] <= 4194304
            assert len(manifest['files']) == group[1]['file_count'] <= 128
            total_files += len(manifest['files'])
            total_bytes += count
            fixture_rows.append({'case': name, 'files': len(manifest['files']), 'bytes': count,
                                 'zip_bytes': len(raw), 'zip_sha256': sha(raw)})
    acceptance = {'schema': 'hepta-registered-stage-route-saved-result-acceptance-v1',
        'all_43_source_pins_and_root_review_verified': True, 'exact_original_tool_terminal_matches': True,
        'cases_passed': 7, 'durable_transition_records': 21,
        'complete_fixture_content_files': total_files, 'complete_fixture_content_bytes': total_bytes,
        'fixtures': fixture_rows, 'verification_target_imports_or_tests': 0,
        'qualification_scope': 'new registered-route paths only, isolated synthetic fixtures',
        'production_installation_or_registry_write': False, 'real_private_stage_success_inferred': False,
        'child_cpu_seconds': receipt['child_cpu_seconds'],
        'child_launch_to_observed_exit_wall_seconds': receipt['child_launch_to_observed_exit_wall_seconds'],
        'parent_cpu_seconds': receipt['parent_cpu_seconds'], 'parent_wall_seconds': receipt['parent_wall_seconds']}
    with (EXEC / 'SAVED_RESULT_ACCEPTANCE.json').open('x') as stream:
        json.dump(acceptance, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps(acceptance, sort_keys=True))


if __name__ == '__main__':
    main()
