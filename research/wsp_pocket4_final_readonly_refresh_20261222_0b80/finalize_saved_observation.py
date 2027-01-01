"""Decode only the saved one-shot H receipts; no Pocket4 access or new computation."""
from pathlib import Path
from zoneinfo import ZoneInfo
import datetime, hashlib, json

ROOT = Path(__file__).resolve().parent
def unwrap(value):
    if 'status' in value:
        assert value['status'] == 'fulfilled'
        value = value['value']
    assert not value.get('isError')
    return value.get('structuredContent') or json.loads(next(x['text'] for x in value['content'] if x['type'] == 'text'))
request = json.loads((ROOT / 'H_REQUEST_FROZEN.json').read_text())
start = unwrap(json.loads((ROOT / 'H_ORIGINAL_START.json').read_text()))
status, logs = map(unwrap, json.loads((ROOT / 'H_ORIGINAL_TERMINAL.json').read_text()))
assert start['job']['args'] == request['args'] and start['job']['idempotency_key'] == request['idempotency_key']
assert start['job']['id'] == status['job_id'] == logs['job_id']
assert status['exit_code'] == 0 and status['state'] == 'succeeded'
assert status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
for name in ('stdout', 'stderr'):
    row = logs[name]
    raw = bytes.fromhex(row['bytes_hex'])
    assert row['offset'] == 0 and row['eof'] and row['next_offset'] == row['size'] == len(raw)
    assert status['log_synced'][name] and not status['log_truncated'][name]
    assert status['log_bytes'][name] == {'seen': len(raw), 'stored': len(raw)}
    (ROOT / (name + '.raw')).write_bytes(raw)
assert (ROOT / 'stderr.raw').read_bytes() == b''
records = [json.loads(line) for line in (ROOT / 'stdout.raw').read_bytes().splitlines()]
assert len(records) == 3
first, result, terminal = records
protocol = json.loads((ROOT / 'PROTOCOL_FROZEN.json').read_text())
assert first['source_sha256'] == protocol['source_sha256'] == hashlib.sha256((ROOT / 'probe.py').read_bytes()).hexdigest()
assert first['kind'] == 'START' and terminal['kind'] == 'TERMINAL'
assert result['complete'] and terminal['complete'] and not result['failures']
assert all(row['event'] == protocol['event'] for row in records)
for name, value in [('RESULT.json', result), ('TERMINAL.json', terminal)]:
    (ROOT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
observed = datetime.datetime.fromisoformat(result['observed_utc'])
by_role = {row['role']: row for row in result['files']}
prior = json.loads((ROOT.parent / 'pocket4_currentness_delivery_v2/RESULT.json').read_text())
prior_roles = {row['role']: row for row in prior['files']}
comparison = {'schema': 'hepta.pocket4-final-refresh-comparison.v1',
    'observed_UTC': observed.isoformat(), 'observed_America_New_York': observed.astimezone(ZoneInfo('America/New_York')).isoformat(),
    'prior_UTC': prior['observed_utc'],
    'checkpoint_comparisons': {role: {'same_SHA256': by_role[role]['sha256'] == prior_roles[role]['sha256'],
        'same_metadata': by_role[role]['identity'] == prior_roles[role]['identity'],
        'sha256': by_role[role]['sha256'], 'bytes': by_role[role]['identity']['bytes']}
        for role in ('candidate', 'adapter', 'base_manifest')},
    'base_same_stat_identity': result['base_stat_only']['identity'] == prior['base_stat_only']['identity'],
    'base_content_read_or_rehashed': False,
    'controller': by_role['control']['projection'], 'input_status': by_role['input']['projection'],
    'current_service_state': result['commands'][0]['projection'],
    'capture_failures': result['capture']['last_failure_diagnostics'],
    'limits': 'recorded, independently read current snapshots; no global process inventory, full journal, full capture chain or new market/weight performance evidence',
    'new_model_training_quote_order_or_service_mutation': 0}
(ROOT / 'OBSERVED_COMPARISON.json').write_text(json.dumps(comparison, ensure_ascii=False, indent=2) + '\n')
pin = lambda p: {'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
check = {'complete': True, 'job_id': status['job_id'], 'durable_exit': 0,
    'original_source_request_and_job_args_match': True,
    'full_stdout': pin(ROOT / 'stdout.raw'), 'full_stderr': pin(ROOT / 'stderr.raw'),
    'result': pin(ROOT / 'RESULT.json'), 'terminal': pin(ROOT / 'TERMINAL.json'),
    'source': pin(ROOT / 'probe.py'), 'protocol': pin(ROOT / 'PROTOCOL_FROZEN.json'),
    'only_saved_bytes_and_timestamp_conversion': True, 'new_remote_reads_or_scientific_calls': 0}
(ROOT / 'SAVED_BYTE_CHECK.json').write_text(json.dumps(check, indent=2) + '\n')
print(json.dumps({'job': status['job_id'], 'UTC': comparison['observed_UTC'], 'New_York': comparison['observed_America_New_York'],
    'result': check['result'], 'stdout': check['full_stdout'], 'terminal': terminal}, ensure_ascii=False))
