"""Preserve and classify the first G failure using saved originals only."""
from pathlib import Path
import json
import hashlib

ROOT = Path(__file__).resolve().parent
checks = []

def read(name):
    return json.loads((ROOT / name).read_text())

def tool(name):
    raw = read(name)
    assert raw.get('isError') is not True
    return raw.get('structuredContent') or json.loads(''.join(c['text'] for c in raw['content'] if c['type'] == 'text'))

def check(label, passed):
    checks.append({'label': label, 'passed': bool(passed)})
    if not passed:
        raise AssertionError(label)

status, logs = tool('NORMAL_STATUS_TOOL.original.json'), tool('NORMAL_LOGS_TOOL.original.json')
start, request = tool('NORMAL_START_TOOL.original.json'), read('NORMAL_REQUEST.original.json')
check('original failed normal', status['state'] == 'failed' and status['exit_code'] == 1 and not status['timed_out'])
check('original normal complete', status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'])
check('same original job', status['job_id'] == logs['job_id'] == start['job']['id'] == '1a2b565350d-d253-387ab')
check('same frozen request', start['job']['args'] == request['args'] and start['job']['idempotency_key'] == request['idempotency_key'])
for name, expected in [('stdout', 1562), ('stderr', 474)]:
    value = logs[name]
    raw = bytes.fromhex(value['bytes_hex'])
    check('complete ' + name, value['offset'] == 0 and value['eof'] and value['size'] == value['next_offset'] == len(raw) == expected)
    check('durable ' + name, status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None and status['log_bytes'][name]['seen'] == expected == status['log_bytes'][name]['stored'])
    check('saved stream ' + name, raw == (ROOT / ('NORMAL_' + name + '.original')).read_bytes())
kernel_bytes = (ROOT / 'KERNEL_RESULT.original.json').read_bytes()
check('original kernel bytes', len(kernel_bytes) == 81131 and hashlib.sha256(kernel_bytes).hexdigest() == '8ac8f3f4fe384c4b1ab377c65b1edd1bdadb53222cab66d645ee7511a838c509')
kernel = json.loads(kernel_bytes)
counts = read('originals/ACTUAL_COUNTS.json')
close = read('originals/CLOSE_RETURN.original.json')
failure = read('originals/FAILURE.json')
check('exact reader failure', failure['type'] == 'KeyError' and failure['message'] == "'manifest_sha256'" and 'a72g_readback.py' in failure['traceback'])
check('completed study, not completed readback', failure['setup']['study_returned'] and failure['setup']['group_closed'] and not failure['setup']['complete_readback'])
for key in ['actual_returned_calls', 'recorded_return_calls', 'durable_return_calls']:
    check('count ' + key, counts['counts'][key] == 1342)
for key in ['pending_return_ids', 'open_call_ids', 'logging_errors', 'actual_returned_without_complete_capture_ids']:
    check('empty ' + key, counts['counts'][key] == [])
total = 0
for role, value in counts['counts']['calls'].items():
    check('role complete ' + role, value['requested'] == value['attempted'] == value['returned'] and value['failed'] == value['refused_before_call'] == 0)
    check('role durable ' + role, counts['counts']['recorded_by_role'][role] == counts['counts']['retained_by_role'][role] == value['returned'])
    total += value['returned']
check('count role sum', total == 1342)
check('closed writer ACK', close['status'] == 'ACKNOWLEDGED_COMPLETE')
check('capture ACK', close['captures_recorded'] == close['captures_durable'] == 2514)
check('event ACK', close['events_recorded'] == close['events_durable'] == 322)
check('frame ACK', close['frontier']['completed_frames'] == close['frontier']['durable_frames'] == 2836)
check('frame file', close['file']['bytes'] == 105854172 and close['file']['sha256'] == '6dbf9e751c48d57b572735d511b71d8d80bf0bea06012d747f5f36f3f24b0351')
semantic = kernel['semantic_counts']
for key, expected in [('actual_generated_bundles', 44), ('actual_generated_payloads', 176), ('actual_hard_scored_bundles', 44), ('dynamic_conditional_nodes', 21), ('static_conditional_nodes', 1), ('new_cache_consumer_named_calls', 35)]:
    check('preserved source semantic field ' + key, semantic[key] == expected)
check('pretarget seal self report', kernel['generation_seal']['target_reads_at_seal'] == 0 and kernel['generation_seal']['actual_bundles'] == 44 and kernel['generation_seal']['actual_payloads'] == 176)
outer_info = tool('OUTER_ARCHIVE_INFO_TOOL.original.json')
science_info = tool('SCIENCE_ARCHIVE_INFO_TOOL.original.json')
receipt = read('originals/first_hard_generation_q1.OUTER_RECEIPT.json')
check('outer archive exact identity', outer_info['size'] == receipt['archive']['archive_record']['bytes'] == 241625458 and outer_info['sha256'] == receipt['archive']['archive_record']['sha256'] == 'bb8d663a00d3d11cf420f79c9cc9a72eb1420fbb292249d47f9669971f6d276f')
check('science archive exact identity', science_info['size'] == 120485987 and science_info['sha256'] == '081ff9cff570da0c97236d369fe1e9d267a98f1d69dbb7e69dd26fbb8ec64e4c')
check('original receipt remains failed', receipt['passed'] is False and receipt['finalization_errors'] == [] and receipt['archive']['preservation_passed'])
report = {
    'schema': 'ndu.actor72.first-failed-G.root-saved-review.v1',
    'saved_original_checks_passed': True, 'checks': len(checks),
    'original_normal_state': 'failed', 'original_exit_code': 1,
    'job': status['job_id'], 'source_commit': '8bff6e715a365f39e899da537f7232f4304987a1',
    'failure': "Readback ABI: m['manifest_sha256'] should select m['frame']['manifest_sha256'].",
    'actual_recorded_durable': 1342, 'writer_ACK_captures': 2514,
    'writer_ACK_events': 322, 'writer_ACK_frames': 2836,
    'returned_generated_bundles': 44, 'returned_generated_payloads': 176,
    'returned_hard_score_rows': 44,
    'original_C_actual_calls': 0,
    'preserved_metadata_error': 'KERNEL.semantic_counts.new_cache_consumer_named_calls=35 is a planned C count, not actual G or C work.',
    'independent_all_typed_and_all_archive_review': 'pending separate read-only operation',
    'original_successful_G_admission_created': False,
    'new_generation_or_target_calls': 0, 'new_C_or_native_calls': 0,
    'automatic_replay': False,
    'outer_archive': {'bytes': outer_info['size'], 'sha256': outer_info['sha256']},
    'science_archive': {'bytes': science_info['size'], 'sha256': science_info['sha256']},
}
(ROOT / 'ROOT_FAILURE_CHECKS.json').write_text(json.dumps(checks, indent=2) + '\n')
(ROOT / 'ROOT_FIRST_G_STATUS.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
