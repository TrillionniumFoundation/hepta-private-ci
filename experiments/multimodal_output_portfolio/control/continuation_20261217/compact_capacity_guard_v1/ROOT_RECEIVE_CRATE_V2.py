import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT / 'ROOT_CRATE_V2_ORIGINALS.json').read_text())
checks = 0

def need(ok, why):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(why)

def unwrap(row):
    if row.get('structuredContent'):
        return row['structuredContent']
    return json.loads('\n'.join(x['text'] for x in row['content'] if x['type'] == 'text'))

request = data['desktop_memory_v2_test_request']
need(request['args'] == ['test', '-p', 'codex-hepta-memory', '--test-threads', '4'], 'original crate command')
start = unwrap(data['desktop_memory_v2_test_start'])
job = start['job']['id']
need(job == '1a294c93eda-d253-6dd', 'original admitted job')
terminal = unwrap(data['desktop_memory_v2_test_status2'])
need(terminal['job_id'] == job and terminal['state'] == 'failed' and terminal['exit_code'] == 100, 'real failed terminal')
for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
    need(terminal[key] is True, key)
need(terminal['cancelled'] is False and terminal['timed_out'] is False, 'no outer process timeout')
streams = {'stdout': bytearray(), 'stderr': bytearray()}
for n in range(1, 6):
    record = unwrap(data[f'desktop_memory_v2_test_read{n}'])
    need(record['job_id'] == job, 'same original job read')
    for name in streams:
        row = record[name]
        raw = bytes.fromhex(row['bytes_hex'])
        need(row['offset'] == len(streams[name]), 'contiguous independent stream offsets')
        need(row['next_offset'] == row['offset'] + len(raw), 'full byte range')
        need(raw.decode('utf-8') == row['text'], 'returned text agrees with original bytes')
        streams[name].extend(raw)
for name, raw in streams.items():
    need(len(raw) == terminal['log_bytes'][name]['seen'] == terminal['log_bytes'][name]['stored'], 'whole original stream')
    need(terminal['log_truncated'][name] is False and terminal['log_synced'][name] is True, 'durable untruncated stream')
    (ROOT / f'ROOT_CRATE_V2_{name.upper()}.txt').write_bytes(raw)
log = streams['stderr'].decode()
need(len(streams['stdout']) == 0 and len(streams['stderr']) == 70665, 'original stream sizes')
need('311 tests run: 310 passed (1 slow), 1 timed out, 8 skipped' in log, 'reported whole suite result')
name = 'logical_turn_registry::capacity_tests::full_registry_refuses_two_row_takeover_but_keeps_physical_terminal_path'
need(log.count('(test timed out)') == 2 and 'TRY 1 TMT [  60.022s]' in log and 'TRY 2 TMT [  60.036s]' in log, 'both original sixty-second attempt timeouts retained')
need(len(re.findall(r'^\s*PASS \[', log, re.M)) == 310, '310 original successful test records')
observed = {}
for case in ('compact_capacity::tests::both_writers_refuse_overflow', 'lease_history_read_accepts_limit_and_rejects_overflow'):
    lines = [line for line in log.splitlines() if case in line]
    observed[case] = lines
need(any('PASS' in line and 'lease_history_read_accepts_limit_and_rejects_overflow' in line for line in log.splitlines()), 'old reader fixture now passes')
compact = [line for line in log.splitlines() if 'PASS' in line and 'compact_capacity' in line]
need(len(compact) == 3, 'all three new Compact functional tests pass')
result = {
    'normal_reception': True, 'checks': checks, 'job_id': job,
    'tested_published_source_commit': '1acf68aa9fef32a5ef275920cb805ee3314452ff',
    'remote_HEAD': '29d8fb2963000e9821b079a9f504d7c5429024db',
    'working_format_only_change_equals_published_commit': True,
    'exit_code': 100, 'suite_passed': False, 'run': 311, 'passed': 310, 'timed_out': 1, 'skipped': 8,
    'original_timeout_attempts': [60.022, 60.036], 'remaining_case': name,
    'compact_success_records': compact, 'reader_fixture_records': observed,
    'no_cap_timeout_or_assertion_change': True,
    'science_or_model_execution_by_receiver': False,
}
(ROOT / 'ROOT_CRATE_V2_NORMAL.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
