# Initial staging script; resulting >512000-byte historical archive must be
# replaced by the lossless member-level repack recorded in
# historical_encoder/LOSSLESS_REPACK_MANIFEST.json before publication.
from pathlib import Path
import hashlib
import json
import shutil

root = Path('/workspace/scratch/4379076ac21a')
work = root / 'episode_work'
out = root / 'hepta_episode_work/qualification/decentralized-cell-learning-20261209-4379/encoder_profile_restore'
out.mkdir(parents=True, exist_ok=False)

def copy(src, relative):
    dst = out / relative
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)

for path in sorted(work.glob('QWEN*.json')):
    copy(path, 'runtime_receipts/' + path.name)
for name in ['COMPUTE_HELP_CURRENT_V1.json', 'COMPUTE_EVALUATE_V1_READ.json', 'COMPUTE_EVALUATE_V1_STATUS.json', 'KAGGLE_MANAGED_INPUT_SOURCE_READ_V1.json']:
    copy(work / name, 'runtime_receipts/' + name)
for name in ['qwen_profile_restore_v1.py', 'qwen_profile_restore_v2.py']:
    copy(work / name, 'source/' + name)
for path in sorted((work / 'encoder_bridge_v1').iterdir()):
    if path.is_file():
        copy(path, 'collected_v1/' + path.name)
for name in ['REMOTE_ASSET_HASHES_V1.json', 'REMOTE_EXISTENCE_V1.json', 'EXTRACTED_MANIFEST.json', 'inspect_known_cache_v2.py', 'live-cold-originals.tar.gz']:
    copy(work / 'encoder_research_v1' / name, 'historical_encoder/' + name)
copy(work / 'encoder_research_v1/originals/rog-v5/assets-manifest.json', 'historical_encoder/ORIGINAL_PINNED_ASSETS.json')
copy(Path(__file__), 'package_encoder_restore_qualification.py')
pins = {
    'schema': 'hepta.encoder-profile-restoration-freeze.v1',
    'historical_source_commit': 'd6536c7976af2e99c4bd4483892f4f8d64e7ae39',
    'historical_source_base': 'bd2442cc15755eb5c79178181706693a638e3a9d',
    'model': 'Qwen/Qwen3-0.6B',
    'revision': 'c1899de289a04d12100db370d81485cdf75e47ca',
    'weights_bytes': 1503300328,
    'weights_sha256': 'f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b',
    'nine_asset_bytes': 1519207673,
    'historical_archive_sha256': 'c9f6fe82d19ef357801cda2c13d2dfaa7c2af44c133ed991edbf7d2019806cd4',
    'new_source_v1_sha256': '19333cc251a29784295e6d81dd770b02e206b30455f9158c9df6318d2c6ac360',
    'new_source_v2_sha256': 'c54d373604826204a32099143c24ca7225d9cff973e3b41bb53173876e990a86',
    'actual_restore_v1': {'request': 'hepta-objective-qwen-profile-4379-v1', 'provider': 'colab', 'account': 'tomas', 'accelerator': 'T4', 'managed_request_state': 'COLLECTED', 'runtime_released': True, 'source_result': 'FAILED_RESOURCE_PREFLIGHT', 'rlimit_fsize_soft': 33554432, 'rlimit_fsize_hard': 33554432, 'weight_download_bytes': 0, 'dependency_installs': 0, 'model_loads': 0, 'model_forwards': 0},
    'alternate_plan_v2': {'request': 'hepta-objective-qwen-kaggle-4379-v2', 'provider': 'kaggle', 'account': 'tomas', 'result': 'NO_READY_ACCOUNT', 'observed_blocker': 'TRANSPORT_ERROR', 'compute_dispatches': 0},
    'new_authenticated_user_episodes': 0,
    'new_learner_training_steps': 0,
    'new_actual_shared_encoder_owner_calls': 0,
    'pinned_usable_checkpoint_currently_restored': False,
}
for relative, expected in [('historical_encoder/live-cold-originals.tar.gz', pins['historical_archive_sha256']), ('source/qwen_profile_restore_v1.py', pins['new_source_v1_sha256']), ('source/qwen_profile_restore_v2.py', pins['new_source_v2_sha256'])]:
    assert hashlib.sha256((out / relative).read_bytes()).hexdigest() == expected
(out / 'SOURCE_AND_RESULT_PINS.json').write_text(json.dumps(pins, indent=2) + '\n')
print(json.dumps({'out': str(out), 'files_before_readme_manifest': len([p for p in out.rglob('*') if p.is_file()])}))
