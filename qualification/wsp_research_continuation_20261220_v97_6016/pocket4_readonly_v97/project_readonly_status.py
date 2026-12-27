"""Verify full tool bytes and publish only research-relevant status fields."""
from pathlib import Path
import hashlib
import json

HERE = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def result(name):
    value = json.loads((HERE / name).read_text())
    assert not value.get('isError')
    return value.get('structuredContent') or json.loads(value['content'][0]['text'])


read = result('STATUS_READ_TOOL.private.json')
adapter = result('ADAPTER_INFO_TOOL.private.json')
assert read['truncated'] is False and read['atomic_snapshot'] is False
assert len(read['files']) == 3
objects, identities = {}, []
for item in read['files']:
    raw = item['text'].encode('utf-8')
    assert item['eof'] and pin(raw) == {'bytes': item['size'], 'sha256': item['sha256']}
    name = '/'.join(Path(item['path']).parts[-2:])
    objects[name] = json.loads(raw)
    identities.append({'name': name, **pin(raw), 'version': item['version']})
    local = HERE / (name.split('/')[0] + '_status.private.json')
    present = local.read_bytes()
    assert present == raw or present == raw + b'\n'
    local.write_bytes(raw)
control, evaluation, inputs = (objects[name + '/status.json'] for name in ('control', 'evaluation', 'input'))
resources = control['resource_diagnostics']['resource_diagnostics']
lineage = control['training_lineage']
health = inputs['data_health']
progress = health['collector_progress']
assert adapter['size'] == 9988 and adapter['sha256'] == '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
public = {
    'schema': 'wsp-pocket4-readonly-current-status-v97',
    'scope': 'Three complete separately versioned files and a separate adapter stat; not a cross-file atomic snapshot',
    'producer_timestamps_are_raw_device_metadata_not_client_current_date_or_research_duration': True,
    'sources': identities,
    'training': {k: control[k] for k in ('state', 'reason', 'job_counts', 'current_blockers')},
    'lineage': {k: lineage[k] for k in ('completed_jobs_are_cumulative_updates', 'optimizer_reset_each_job', 'optimizer_reset_between_epochs', 'mode')},
    'resources': {'memory_available_bytes': resources['memory_bytes']['MemAvailable'],
        'minimum_available_bytes': resources['minimum_available_bytes'],
        'resource_blockers': resources['reasons'], 'full_memory_psi': resources['full_memory_psi'],
        'workload_causal_attribution_established': False},
    'evaluation': {k: evaluation[k] for k in ('active_prediction_workers', 'counts', 'observed', 'censored', 'automatic_trading', 'broker_orders_sent')},
    'input': {'process_state': inputs['process_state'], 'data_state': health['data_state'],
        'current_segment_counts': health['current_segment_counts'], 'failure_reasons': progress['failure_reasons'],
        'count_semantics': progress['count_semantics'], 'last_valid_quote': health['last_valid_quote'],
        'quote_fresh_now': health['quote_fresh_now'], 'valid_capture_ratio': progress['valid_capture_ratio']},
    'adapter': {'bytes': adapter['size'], 'sha256': adapter['sha256'], 'version': adapter['version'],
        'unchanged_from_frozen_research_checkpoint': True},
    'production_parameter_writes': 0, 'new_training_or_prediction_workers': 0,
    'active_quote_or_broker_requests': 0, 'new_model_forward_calls': 0,
}
path = HERE / 'PUBLIC_SUMMARY.json'
with path.open('x') as stream:
    json.dump(public, stream, ensure_ascii=False, indent=2)
    stream.write('\n')
print(json.dumps({'summary': pin(path.read_bytes()), 'scientific_calls': 0}))
