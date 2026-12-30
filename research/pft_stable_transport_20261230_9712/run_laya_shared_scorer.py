"""Read-only shared-head qualification; all input/output tensors stay private."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.parameter_field.shared_scorer import solve_shared_scorer


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def log_softmax(logits):
    shifted = logits.astype(np.float64) - np.max(logits, axis=1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))


def metrics(logits, target, slots, semantic_maps):
    lp, tp = log_softmax(logits), log_softmax(target)
    kl = (np.exp(tp) * (tp - lp)).sum(axis=1)
    residual = logits - target
    residual -= residual.mean(axis=1, keepdims=True)
    predicted = logits.argmax(axis=1)
    semantics = [mapping[int(slot)] for mapping, slot in zip(semantic_maps, predicted)]
    return {'centered_rmse': float(np.sqrt(np.mean(residual ** 2))),
            'centered_max_abs': float(np.abs(residual).max()),
            'mean_forward_kl_clipped': float(np.maximum(kl, 0).mean()),
            'minimum_raw_forward_kl': float(kl.min()),
            'historical_accuracy': float(np.mean(predicted == slots)),
            'historical_nll': float(-lp[np.arange(len(slots)), slots].mean()),
            'predicted_semantics': semantics,
            'paired_order_semantic_agreement': float(np.mean(np.array(semantics)[::2] == np.array(semantics)[1::2]))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--binding', required=True)
    parser.add_argument('--outdir', required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    here = Path(__file__).resolve().parent
    protocol_path = here / 'LAYA_PROTOCOL.json'
    protocol = json.loads(protocol_path.read_text())
    if digest(args.input) != protocol['input_npz_sha256']:
        raise ValueError('private tensor identity mismatch')
    binding = json.loads(Path(args.binding).read_text())
    groups = binding['groups']
    prefixes = [g['prefix'] for g in groups]
    semantic_maps = [g['slot_to_semantic'] for g in groups]
    slots = np.array([m.index(g['target_semantic_class']) for g, m in zip(groups, semantic_maps)])
    with np.load(args.input, allow_pickle=False) as data:
        hidden = np.stack([data[p + '_child_h3'][0] for p in prefixes])
        captured = np.stack([data[p + '_child_logits'][0] for p in prefixes])
        parent = np.stack([data[p + '_parent_logits'][0] for p in prefixes]).astype(np.float64)
        base = data['base_scorer3_weight_f32'].copy()
        bias = data['base_scorer3_bias_f32'].copy()
        old_a = data['child_scorer3_A'].copy()
        old_b = data['child_scorer3_B'].copy()
    assert hidden.shape == (6, 7, 768) and base.shape == old_a.shape == (1, 768)
    assert old_b.shape == (1, 1) and np.isfinite(old_b).all()
    prior = base[0].astype(np.float64) + float(old_b[0, 0]) * old_a[0].astype(np.float64)
    hc = hidden.astype(np.float64) - hidden.astype(np.float64).mean(axis=1, keepdims=True)
    ridge_unit = float(np.sum(hc ** 2) / (42 * 768))
    radius_unit = float(np.linalg.norm(prior))
    desired = np.full((6, 7), np.log(0.1 / 6))
    desired[np.arange(6), slots] = np.log(0.9)
    targets = [('retain_parent', parent), ('historical_target', desired)]
    artifacts, records = {}, []
    baseline_native = (hidden @ base.T + bias + (hidden @ old_a.T) @ old_b.T)[..., 0]
    torch_context = None
    try:
        import torch
        torch.set_num_threads(1)
        torch_context = torch
    except ImportError:
        pass
    for objective_id, target in targets:
        for spec in protocol['candidates']:
            candidate_id = objective_id + '__' + spec['id']
            row = {'id': candidate_id, 'configuration': spec, 'objective': objective_id}
            fit_started = time.perf_counter()
            radius = None if spec.get('radius_fraction') is None else radius_unit * spec['radius_fraction']
            ridge = ridge_unit * spec.get('ridge_eta', 0.0)
            try:
                if spec['id'] == 'unchanged':
                    proposed, diagnostics, adapter_a = prior.copy(), None, old_a.copy()
                else:
                    solved = solve_shared_scorer(hidden, target, prior, ridge=ridge, radius=radius)
                    proposed, diagnostics = solved.weight, solved.diagnostics
                    if old_b[0, 0] == 0:
                        raise ValueError('fixed B is zero: an A-only edit is unreachable')
                    adapter_a = ((proposed[None, :] - base.astype(np.float64)) / float(old_b[0, 0])).astype(np.float32)
                physical32 = proposed.astype(np.float32)
                represented_lora = base[0].astype(np.float64) + float(old_b[0, 0]) * adapter_a[0].astype(np.float64)
                physical_norm = float(np.linalg.norm(physical32.astype(np.float64) - prior))
                lora_norm = float(np.linalg.norm(represented_lora - prior))
                limit = None if radius is None else radius + protocol['budget_atol'] + protocol['budget_rtol'] * radius
                direct_logits = hidden @ physical32[:, None] + bias
                native_logits = (hidden @ base.T + bias + (hidden @ adapter_a.T) @ old_b.T)[..., 0]
                merged_logits = hidden.astype(np.float64) @ represented_lora + float(bias[0])
                nominal_logits = hidden.astype(np.float64) @ proposed + float(bias[0])
                finite = all(np.isfinite(x).all() for x in [physical32, adapter_a, native_logits, direct_logits])
                row.update({'status': 'computed', 'solver_diagnostics': diagnostics,
                            'ridge': ridge, 'radius': radius, 'stored_budget_limit': limit,
                            'physical_float32_update_norm': physical_norm,
                            'represented_lora_update_norm': lora_norm,
                            'direct_stored_budget_passed': limit is None or physical_norm <= limit,
                            'lora_stored_budget_passed': limit is None or lora_norm <= limit,
                            'finite_stored_and_numpy_replay': bool(finite),
                            'nominal_float64_metrics': metrics(nominal_logits, target, slots, semantic_maps),
                            'direct_float32_metrics': metrics(direct_logits[..., 0].astype(np.float64), target, slots, semantic_maps),
                            'lora_numpy_float32_metrics': metrics(native_logits.astype(np.float64), target, slots, semantic_maps),
                            'numpy_native_vs_merged_float64_max_abs': float(np.max(np.abs(native_logits - merged_logits))),
                            'numpy_native_vs_nominal_float64_max_abs': float(np.max(np.abs(native_logits - nominal_logits)))})
                artifacts[candidate_id + '__physical64'] = proposed
                artifacts[candidate_id + '__physical32'] = physical32
                artifacts[candidate_id + '__A32'] = adapter_a
                artifacts[candidate_id + '__numpy_logits32'] = native_logits
                row['torch_replay_verified'] = False
                if torch_context is not None:
                    torch = torch_context
                    x = torch.from_numpy(hidden.copy())
                    torch_logits = (torch.nn.functional.linear(x, torch.from_numpy(base), torch.from_numpy(bias)) +
                                    torch.nn.functional.linear(torch.nn.functional.linear(x, torch.from_numpy(adapter_a)),
                                                               torch.from_numpy(old_b)))[..., 0].numpy()
                    row['torch_replay_verified'] = bool(np.isfinite(torch_logits).all())
                    row['lora_torch_float32_metrics'] = metrics(torch_logits.astype(np.float64), target, slots, semantic_maps)
                    row['torch_vs_numpy_native_max_abs'] = float(np.max(np.abs(torch_logits - native_logits)))
                    artifacts[candidate_id + '__torch_logits32'] = torch_logits
                row['all_declared_gates_passed'] = bool(finite and row['direct_stored_budget_passed'] and
                                                       row['lora_stored_budget_passed'] and row['torch_replay_verified'])
            except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
                row.update({'status': 'failed', 'error_type': type(error).__name__, 'error': str(error),
                            'all_declared_gates_passed': False})
            row['qualification_seconds'] = time.perf_counter() - fit_started
            records.append(row)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    artifact_path = outdir / 'LAYA_CANDIDATES.private.npz'
    np.savez_compressed(artifact_path, **artifacts)
    result = {
        'schema': 'hepta.laya-shared-scorer-qualification.v1',
        'protocol_sha256': digest(protocol_path), 'input_sha256': digest(args.input),
        'binding_sha256': digest(args.binding), 'runner_sha256': digest(__file__),
        'shared_solver_sha256': digest(ROOT / 'tools/parameter_field/shared_scorer.py'),
        'stable_solver_sha256': digest(ROOT / 'tools/parameter_field/stable_transport.py'),
        'candidate_archive_sha256': digest(artifact_path),
        'python': platform.python_version(), 'numpy': np.__version__,
        'torch': None if torch_context is None else torch_context.__version__,
        'ridge_unit': ridge_unit, 'radius_unit': radius_unit,
        'captured_baseline_vs_numpy_native_max_abs': float(np.max(np.abs(captured - baseline_native))),
        'qualification_wall_seconds': time.perf_counter() - started,
        'configuration_count': len(records), 'records': records,
        'data_scope': protocol['evaluation_scope'], 'production_modified': False,
        'native_torch_followup_required': torch_context is None,
    }
    (outdir / 'LAYA_RESULTS.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'configuration_count': len(records), 'computed': sum(x['status'] == 'computed' for x in records),
                      'gates_passed': sum(x['all_declared_gates_passed'] for x in records),
                      'archive_sha256': result['candidate_archive_sha256'],
                      'wall_seconds': result['qualification_wall_seconds']}, indent=2))


if __name__ == '__main__':
    main()
