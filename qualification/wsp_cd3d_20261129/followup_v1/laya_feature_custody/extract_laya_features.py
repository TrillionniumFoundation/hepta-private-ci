"""Independent CPU research replay of pinned actual Laya weights and sealed rows."""
from pathlib import Path
import hashlib
import json
import os
import platform
import resource
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'trader_repo/research/neuron_learning'))
import torch
from safetensors.torch import load_file, save_file
from laya_cell.integrity import digest, read_json, sha_file, CODE_BLOBS, git_blob
from laya_cell.model import load_verified_laya
from laya_cell.resident_model import ResidentDecisionCell
from laya_cell.dataset import encode_rows, CAUSAL_STATE_FIELDS
from laya_cell.resident_price_input import RAW
from laya_cell.resident_row_accounting import row_id
from laya.common import build_sequence

torch.set_num_threads(2)
torch.set_num_interop_threads(1)
started = time.monotonic()
available = next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()
                 if line.startswith('MemAvailable:'))
if available < 3*1024**3:
    raise RuntimeError('Research resume needs 3 GiB available memory before model loading')
protocol = read_json(ROOT / 'Laya_Experiment_Protocol.json')
assert protocol['protocol_sha256'] == digest({k: v for k, v in protocol.items() if k != 'protocol_sha256'})
assert sha_file(ROOT / 'public_base/model.safetensors') == protocol['base_sha256']
assert sha_file(ROOT / 'parent.safetensors') == protocol['parent_sha256']
assert sha_file(ROOT / 'dataset.json') == protocol['dataset_sha256']
rows = read_json(ROOT / 'eligible_rows.json', 8*1024**2)
assert len(rows) == 512
parent_manifest = read_json(ROOT / 'parent-candidate.json')
assert parent_manifest['candidate_id'] == digest({k: v for k, v in parent_manifest.items() if k != 'candidate_id'})
assert parent_manifest['adapter_sha256'] == protocol['parent_sha256']
model, tokenizer, base_id = load_verified_laya(ROOT / 'public_base', read_json(ROOT / 'base-manifest.json'), enforce_gpu=False)
assert base_id == parent_manifest['base_id']
cell = ResidentDecisionCell(model, base_id)
cell.restore_parent(load_file(str(ROOT / 'parent.safetensors')), allow_scorer_only=True)
cell.eval()
loaded = time.monotonic()
dest = ROOT / 'feature_chunks'
dest.mkdir(exist_ok=True)
manifest_path = ROOT / 'Laya_Feature_Manifest.json'
if manifest_path.exists():
    raise RuntimeError('Completed artifact already exists; inspect instead of repeating inference')
captured = {}
hooks = [cell.model.scorer.register_forward_pre_hook(lambda _m, args: captured.update(features=args[0].detach().clone())),
         cell.model.scorer[3].register_forward_pre_hook(lambda _m, args: captured.update(last_input=args[0].detach().clone()))]
chunk_receipts, token_rows = [], []
existing = []
interruption = read_json(ROOT / 'Laya_Extraction_Interruption.json')
assert sha_file(ROOT / 'extract_laya_features_first_attempt.py') == interruption['first_attempt_source_sha256']
old_chunks = {item['start']: item for item in interruption['completed_chunks']}
for start in range(0, len(rows), 32):
    path = dest / f'features-{start:04d}.safetensors'
    metadata_path = path.with_suffix('.json')
    if path.exists() or metadata_path.exists():
        assert start in old_chunks and path.exists() and metadata_path.exists()
        old = old_chunks[start]
        assert sha_file(path) == old['sha256'] and sha_file(metadata_path) == old['receipt_sha256']
        receipt = read_json(metadata_path)
        assert receipt['start'] == start and receipt['rows'] == receipt['encoder_forwards'] == 32
        for local, record in enumerate(receipt['row_records']):
            row = rows[start+local]
            state = {name: row['state'][name] for name in CAUSAL_STATE_FIELDS}
            assert record['index'] == start+local and record['row_id'] == row_id(row)
            assert record['input_digest'] == digest({'state':state,'question':row['question']})
        existing.append(start)
        chunk_receipts.append(receipt)
assert sum(item['rows'] for item in chunk_receipts) == interruption['completed_rows']
full_calls = 0
try:
    with torch.no_grad():
        for start in range(0, len(rows), 32):
            if start in existing:
                continue
            buffer = {name: [] for name in ('features', 'last_input', 'marker_mask', 'parent_logits', 'parent_action_logits')}
            records = []
            chunk_started = time.monotonic()
            for index in range(start, min(start+32, len(rows))):
                row = rows[index]
                state = {name: row['state'][name] for name in CAUSAL_STATE_FIELDS}
                ids, markers, options, truncation = build_sequence(tokenizer, state, row['question'], max_len=1024,
                    head_max_len=256, return_stats=True, return_truncation_stats=True)
                assert not truncation['truncated'] and len(markers) == options['options_distinct'] == 7
                batch = encode_rows(tokenizer, [row], price_input_profile=RAW)
                captured.clear()
                logits, action = cell(**batch)
                full_calls += 1
                assert set(captured) == {'features', 'last_input'}
                assert all(torch.isfinite(value).all() for value in captured.values())
                for name in ('features', 'last_input'):
                    buffer[name].append(captured[name].cpu().contiguous())
                buffer['marker_mask'].append(batch['marker_mask'].cpu().contiguous())
                buffer['parent_logits'].append(logits.cpu().contiguous())
                buffer['parent_action_logits'].append(action.cpu().contiguous())
                records.append({'index': index, 'row_id': row_id(row), 'input_digest': digest({'state':state,'question':row['question']}),
                                'token_count': len(ids), 'truncation': truncation})
            tensors = {name: torch.cat(values, dim=0) for name, values in buffer.items()}
            path = dest / f'features-{start:04d}.safetensors'
            save_file(tensors, str(path))
            receipt = {'start': start, 'rows': len(records), 'file': path.name, 'sha256': sha_file(path),
                       'execution_source_sha256': sha_file(Path(__file__)),
                       'row_records': records, 'encoder_forwards': len(records), 'wall_seconds': time.monotonic()-chunk_started}
            path.with_suffix('.json').write_text(json.dumps(receipt, indent=2)+'\n')
            chunk_receipts.append(receipt)
            print(json.dumps({'done': start+len(records), 'total': len(rows), 'encoder_forwards': full_calls,
                              'chunk_seconds': receipt['wall_seconds'], 'wall_seconds': time.monotonic()-started}), flush=True)
finally:
    for hook in hooks:
        hook.remove()
cell.assert_frozen()
result = {'schema': 'hepta.laya.actual-frozen-price-features.v1', 'protocol_sha256': protocol['protocol_sha256'],
          'base_id': base_id, 'parent_candidate_id': parent_manifest['candidate_id'],
          'dataset_sha256': protocol['dataset_sha256'], 'parent_sha256': protocol['parent_sha256'],
          'script_sha256': sha_file(Path(__file__)), 'upstream_unchanged': True,
          'numerical_backend': {'python': sys.version, 'torch': str(torch.__version__), 'device': 'cpu',
                                'threads': 2, 'platform': platform.platform(), 'dtype': 'float32'},
          'backend_is_live_pocket4_hip': False, 'production_admission_or_training_invoked': False,
          'encoder_forwards': full_calls+interruption['completed_rows'],
          'encoder_forwards_field_scope': 'PERSISTED_COMPLETE_ROWS_NOT_EXACT_TOTAL_ATTEMPTS',
          'resume_confirmed_encoder_forwards': full_calls,
          'encoder_forward_attempt_bounds': {'lower': full_calls+interruption['completed_rows'],
               'upper': full_calls+interruption['completed_rows']+interruption['uncommitted_forward_calls_upper_bound'],
               'exact_total_known': False},
          'reused_completed_rows': interruption['completed_rows'],
          'first_attempt_source_sha256': interruption['first_attempt_source_sha256'],
          'interruption_receipt_sha256': sha_file(ROOT / 'Laya_Extraction_Interruption.json'),
          'optimizer_steps': 0, 'backward_calls': 0,
          'load_seconds': loaded-started, 'wall_seconds': time.monotonic()-started,
          'max_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
          'chunks': chunk_receipts}
result['manifest_digest'] = digest(result)
manifest_path.write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps({k: v for k, v in result.items() if k != 'chunks'}), flush=True)
