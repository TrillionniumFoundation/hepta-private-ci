"""Verify recorded bytes and derive costs; execute no original worker/program."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def line(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode()


raw_reads = json.loads((ROOT / 'ORIGINAL-H-READS.json').read_bytes())
files = {}
for key in ('tool_native_v1_small_originals', 'tool_native_v1_public_result_originals'):
    original = json.loads(raw_reads[key]['content'][0]['text'])
    for item in original['files']:
        raw = item['text'].encode()
        assert len(raw) == item['size'] and sha(raw) == item['sha256']
        files[item['path']] = raw


def get(suffix):
    found = [v for k, v in files.items() if k.endswith('/' + suffix)]
    assert len(found) == 1
    return json.loads(found[0])


initial = get('INITIAL-RETURN.json')
terminal = get('initial/worker/TERMINAL.json')
preparation = get('initial/worker/PREPARATION.json')
child = get('initial/worker/stdout.json')
first = json.loads((ROOT / 'INITIAL-FREEZE.json').read_bytes())
second = json.loads((ROOT / 'RESTORE-FREEZE.json').read_bytes())
first_proposal = json.loads(first['complete_proposal_utf8'])
second_proposal = json.loads(second['complete_proposal_utf8'])
payloads = [v for k, v in files.items() if '/payloads/' in k]
assert len(payloads) == 1
payload = payloads[0]
assert payload == line(child['artifact'])
assert len(payload) == child['artifact_bytes'] == 22405
child_bytes = next(v for k, v in files.items() if k.endswith('/initial/worker/stdout.json'))
assert terminal['stdout_sha256'] == sha(child_bytes)
assert sha(payload) == child['artifact_sha256'] == second_proposal['immutable_artifact_pin']['manifest']['content_digest']
assert child['prior_artifact_sha256'] == first_proposal['immutable_artifact_pin']['manifest']['content_digest']
assert first_proposal['complete_public_inputs_utf8'] == second_proposal['complete_public_inputs_utf8']
public = json.loads(first_proposal['complete_public_inputs_utf8'])
assert len(public['sources']) == len(child['actual_source_read_manifest']) == 14
assert len(public['stage_windows']) == len(child['actual_window_read_manifest']) == 2
assert len(child['artifact']['checkpoint']['sources']) == 14
assert len(child['artifact']['checkpoint']['stage_windows']) == 2
assert child['artifact']['checkpoint']['derived']['functional_facts'] == 6
assert child['status'] == 'COMPLETED' and child['mode'] == 'migrate'
assert child['native_authority'] is False and child['qualified_risk'] is None
assert child['additional_tool_calls'] == child['neural_forwards'] == child['independent_science_n'] == 0
assert terminal['exit_code'] == 0 and terminal['signal'] is None and terminal['refusal'] is None
assert initial['original_error'] is None and initial['original']['capture_error'] is None
assert all(v == {'status': 'PASSED'} for v in initial['original']['postchecks'].values())
for freeze in (first, second):
    assert freeze['status'] == 'ORIGINAL_CURRENT_FREEZE'
    assert freeze['operation_error'] is None and freeze['postcheck_error'] is None
root_ack, derived_ack = get('ROOT-PUBLICATION-RETURN.json'), get('TRAINED-PUBLICATION-RETURN.json')
for ack in (root_ack, derived_ack):
    assert ack['original_error'] is None and ack['original_receipt']['grants_any'] is False
assert derived_ack['source_postcheck_error'] is None
assert all(v is None for v in get('PUBLICATION-OUTER-CHECKS.json').values())
assert derived_ack['original_receipt']['registry_head_digest'] == second_proposal['immutable_artifact_pin']['registry']['head_digest']
transfer = json.loads((ROOT / 'ARCHIVE-ORIGINAL-RECEIPTS.json').read_bytes())
metadata = json.loads(transfer['archive_metadata_original']['content'][0]['text'])['files']
stage = json.loads(next(v['text'] for v in metadata if v['path'].endswith('/STAGE-RECONCILIATION.json')))
assert stage['not_indexed_now'] == stage['indexed_but_missing_now'] == []
assert all(v == {'exists': False} for v in stage['stage_path_status'].values())
gate = get('RESULT.json')
assert gate['selected_test_pass'] is False and gate['actual_chain'] is None and gate['source_unchanged'] is True
result = {
    'schema': 'hepta.original-tool-lifecycle-cost-diagnosis.v1',
    'original_source': 'fe353a55cf4aa99c64654444a5f34042e1c1f996',
    'original_job': '1a2561427c9-e37d-1ca62', 'original_harness_status': 'TIMEOUT',
    'initial_native_update': 'COMPLETED_WITH_ALL_RECORDED_POSTCHECKS',
    'authored_and_derived_publication_acks': 2, 'cold_current_freeze': 'COMPLETED',
    'second_worker': 'NO_OBSERVED_STARTUP_EVIDENCE', 'full_chain': 'NOT_COMPLETED',
    'last_durable_stage': 'RESTORE-FREEZE.json; exact running line at timeout not observed',
    'observed_original_python_workers': 1, 'observed_original_state_changing_updates': 1,
    'completed_second_worker_restores': 0, 'withdrawal_check_completed': False,
    'complete_child_output_equals_published_payload': True, 'payload_sha256': sha(payload),
    'payload_bytes': len(payload), 'sources': 14, 'stage_windows': 2, 'functional_facts': 6,
    'cost': {'first_freeze_ns': first['elapsed_nanos'], 'initial_native_update_ns': initial['original']['actual_elapsed_nanos'],
        'second_freeze_ns': second['elapsed_nanos'], 'worker_scope_elapsed_ns': terminal['process_elapsed_nanos'],
        'private_package_staging_ns': preparation['private_source_staging_nanos'],
        'child_cpu_seconds': child['process_cpu_seconds'], 'child_wall_seconds': child['wall_seconds'],
        'child_cost_scope': child['cost_scope'], 'wrapper_wall_ns': gate['wall_ns'],
        'warning': 'Scopes overlap; do not sum nested timings. Worker scope includes actual current checks and is not Python compute time.'},
    'scope_cost_original': initial['original']['scope_cost'],
    'new_candidate_or_tool_executions_in_diagnosis': 0, 'independent_science_n': 0,
    'historical_tool_execution_has_native_custody': False, 'independent_goal_error_labels': 0,
    'adoption': 'NO_ADOPTION', 'full_archive_status': 'REMOTE_COMPLETE_LOCAL_PREFIX_ONLY',
    'archive_sha256': '894880d88857d18bb8542f7ac30ca0e1d6b3ad63fb4ffea754da0c2dc49eb38d',
}
raw = line(result)
(ROOT / 'DERIVED-RESULT.json').open('xb').write(raw)
print(json.dumps({'status': 'ORIGINAL_BYTE_JOINS_VERIFIED', 'result_bytes': len(raw), 'result_sha256': sha(raw)}))
