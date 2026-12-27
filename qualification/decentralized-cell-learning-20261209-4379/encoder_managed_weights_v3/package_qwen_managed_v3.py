from pathlib import Path
import hashlib
import json
import shutil

root = Path('/workspace/scratch/4379076ac21a')
work = root / 'episode_work'
out = root / 'hepta_episode_work/qualification/decentralized-cell-learning-20261209-4379/encoder_managed_weights_v3'
out.mkdir(parents=True, exist_ok=False)

def copy(source, dest):
    target = out / dest
    target.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(source, target)

def sha(data):
    return hashlib.sha256(data).hexdigest()

for path in sorted(work.glob('QWEN_MANAGED_*V3*.json')):
    copy(path, 'runtime_receipts/' + path.name)
for name in ['QWEN_MANAGED_METADATA_V1_BOUND_FAILURE.json', 'QWEN_MANAGED_METADATA_V2_READ.json']:
    copy(work / name, 'runtime_receipts/' + name)
for name in ['PROVIDER_LOG_ORIGINAL.json', 'RESULT_FROM_STDOUT.json']:
    copy(work / 'qwen_managed_v3' / name, 'evidence/' + name)
copy(work / 'qwen_profile_restore_v3.py', 'source/qwen_profile_restore_v3.py')
copy(Path(__file__), 'package_qwen_managed_v3.py')

provider = json.loads((out / 'runtime_receipts/QWEN_MANAGED_PROVIDER_LOGS_V3.json').read_text())
read = json.loads(provider['read']['value']['content'][0]['text'])
assert read['stdout']['eof'] and read['stderr']['text'] == ''
page = json.loads(read['stdout']['text'])['result']
log = (out / 'evidence/PROVIDER_LOG_ORIGINAL.json').read_bytes()
assert log == page['text'].encode() and len(log) == page['snapshot_bytes'] == 4744
assert sha(log) == page['snapshot_sha256'] == '2272604125bdd95bc0d7a13d403cea4b2aa65f0438b18baaf0df503b0b24e5a3'
assert page['eof'] and not page['redacted'] and page['cursor'] == '0:0' and page['next_cursor'] == '0:4744'
assert page['request_id'] == 'hc-8b3546db5f3eb8e645086823d6834685427475e0' and page['notebook_version'] == 1
result, = [json.loads(entry['data']) for entry in json.loads(log) if entry['stream_name'] == 'stdout']
assert result == json.loads((out / 'evidence/RESULT_FROM_STDOUT.json').read_text())
assert sha((out / 'source/qwen_profile_restore_v3.py').read_bytes()) == result['source_sha256']
assert result['source_sha256'] == '5aab252ea8f2570a32629a43ffb5d83863809b85fdbe8adaa1ea8987da503156'
weight = result['managed_weight']
assert weight['verified'] and weight['stable_stat_before_after'] and weight['bytes_read'] == 1503300328
assert weight['sha256'] == weight['expected_sha256'] == 'f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b'
assert not result['ok'] and result['error_type'] == 'TimeoutExpired'
assert result['package_install_attempts'] == 1 and result['downloaded_bytes'] == 0
assert result['model_loads'] == result['forward_attempts'] == result['forward_completed'] == 0
assert result['training_updates'] == result['user_episodes'] == result['new_task_utility_samples'] == 0
assert not result['resource_limits_changed'] and not result['authenticated_agentd_source']
pin = {
    'schema': 'hepta.managed-qwen-weight-qualification.v3',
    'historical_pin_source': '../encoder_profile_restore/historical_encoder/ORIGINAL_PINNED_ASSETS.json',
    'model': 'Qwen/Qwen3-0.6B', 'revision': 'c1899de289a04d12100db370d81485cdf75e47ca',
    'model_source': result['declared_model_source'],
    'provider_task': {'request_id': 'hepta-objective-qwen-managed-4379-v3', 'provider_request_id': page['request_id'],
                      'version': page['notebook_version'], 'state': 'ERROR', 'submissions': 1,
                      'compute_router_collection': 'RECONCILIATION_REQUIRED after transport errors; no artifact return',
                      'official_provider_log_verified': True, 'provider_log_snapshot_sha256': sha(log)},
    'source_sha256': result['source_sha256'], 'weight_identity': weight,
    'model_directory_equals_historical_revision': False, 'known_directory_differences': result['known_mount_differences'],
    'small_asset_verifications': 0, 'one_bounded_install_attempt_timed_out': True,
    'dependency_transfer_bytes': None, 'dependency_transfer_bytes_reason': 'pip subprocess timed out and failed-version artifacts are unavailable; not zero by inference',
    'model_asset_download_bytes': 0, 'weight_bytes_written': 0,
    'model_loads': 0, 'model_forward_attempts': 0, 'model_forward_completed': 0,
    'new_authenticated_user_episodes': 0, 'new_training_steps': 0,
    'new_actual_shared_encoder_owner_calls': 0, 'actual_accelerator_execution_verified': False,
    'program_wall_seconds': result['wall_seconds'],
}
(out / 'SOURCE_AND_RESULT_PINS.json').write_text(json.dumps(pin, indent=2) + '\n')
print(json.dumps({'out': str(out), 'files': sum(path.is_file() for path in out.rglob('*')), 'log_sha256': sha(log)}))
