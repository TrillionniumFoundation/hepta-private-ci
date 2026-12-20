"""Freeze completed source, original results and current truthful status; no project execution."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'publication_rate_encoder_native_v1'
PREFIX = 'experiments/multimodal_output_portfolio/control/continuation_20261217/'
entries = {}


def identity(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def add(path, origin, destination=None):
    path = path.resolve()
    assert path.is_relative_to(ROOT) and path.is_file(), path
    raw = path.read_bytes()
    raw.decode('utf-8')
    target = destination or PREFIX + str(path.relative_to(ROOT))
    row = {'local_path': str(path), 'repo_path': target, 'bytes': len(raw),
           'sha256': hashlib.sha256(raw).hexdigest(), 'git_blob': identity(raw),
           'binary': False, 'origin': origin}
    if target in entries:
        assert all(entries[target][key] == row[key] for key in ('local_path','repo_path','bytes','sha256','git_blob','binary'))
    else:
        entries[target] = row


for directory in [
    'ndu_running_reward_adjoint_impl_v1', 'ndu_running_reward_adjoint_peer_v1',
    'encoder_sufficiency_ndu_v1', 'encoder_sufficiency_ndu_peer_v1',
    'hia_q16_exact_core_static_v1', 'neural_media_training_data_reception_v1',
    'supervisor_signed_mutation_outcome_v2', 'f16_capacity_integration_v1',
    'f16_capacity_regression_fixture_v1', 'compact_capacity_guard_v1',
]:
    folder = ROOT / directory
    assert folder.is_dir()
    for path in sorted(folder.rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts or 'ROOT_PATCH_REPLAY' in path.parts or path.suffix in ['.pyc','.sqlite3']:
            continue
        add(path, 'frozen source, original execution, static review or truthful blocked-state record')

for name in ['batch_20_native_agentd_learning_consumers_9b849', 'batch_21_terminal_cell_training_consumers_9b849', 'batch_22_shadow_training_owner_current_9b849']:
    folder = ROOT / 'main_bbe2_remaining_source_audit_v1' / name
    delivery = json.loads((folder / 'DELIVERY.json').read_text())
    assert delivery['source_commit'] == '9b849ab60cb26677831b3fcac409317093e9585e'
    for row in delivery['payload_files']:
        path = folder / row.get('file', row.get('path'))
        raw = path.read_bytes()
        assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256'] and identity(raw) == row['git_blob']
        add(path, 'complete-read audit metadata with fixed original source identity')
    for path in sorted(folder.iterdir()):
        if path.is_file() and (path.name.startswith(('ROOT_','ERRATUM_')) or path.name == 'DELIVERY.json'):
            add(path, 'original audit delivery and independent ROOT acceptance')

for path in [ROOT / 'build_rate_encoder_native_publication.py', OUT / 'PROGRESS_ZH.md']:
    add(path, 'this publication source and progress')
add(OUT / 'CURRENT_STATUS_20261214_ZH.md', 'canonical current status',
    'experiments/multimodal_output_portfolio/control/CURRENT_STATUS_20261214_ZH.md')

rows = sorted(entries.values(), key=lambda row: row['repo_path'])
assert all(row['bytes'] <= 2 * 1048576 for row in rows)
queue = {'schema': 'hepta.root.rate-encoder-native-publication.v1',
         'repository': 'TrillionniumFoundation/hepta-private-ci',
         'branch': 'research/ndu-controlled-generation-20261213',
         'expected_parent': 'f376b2f658beacef4aa75ff2bee53877801cc56b',
         'base_tree': '1faae0803ae5d7e89458a62a76aaf3c1880cb12e',
         'entries': rows, 'path_count': len(rows),
         'unique_blobs': len({row['git_blob'] for row in rows}),
         'total_path_bytes': sum(row['bytes'] for row in rows),
         'accepted_audit_paths': 1093, 'whole_repository_audit_complete': False,
         'source_audit_commit': '9b849ab60cb26677831b3fcac409317093e9585e',
         'observed_live_main': 'dd25ea192c1be82044066706d38d894f74865ee6',
         'production_PRs': [8686,8692,8698], 'all_production_gates_passed': False}
(OUT / 'PUBLICATION_QUEUE.json').write_text(json.dumps(queue, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({key: value for key, value in queue.items() if key != 'entries'}))
