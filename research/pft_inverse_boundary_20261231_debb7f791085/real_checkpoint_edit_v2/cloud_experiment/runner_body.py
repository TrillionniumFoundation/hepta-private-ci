"""Real checkpoint row/suffix experiment, with no production activation."""

import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time
import traceback

START_WALL = time.perf_counter()
START_CPU = time.process_time()

import numpy as np
import torch
from torch.nn import functional as F

from protected_row import Policy, row_candidate
from independent_checks import check_factors, torch_port_check
from margin_edit import NumericalPolicy, choice_constraints, solve_minimum_norm
from input_contract import verified_npz, validate_heads, validate_parent, strict_json
from row_obstruction import necessary_row_budget


def tensor(array):
    return torch.from_numpy(np.array(array, dtype=np.float32, copy=True))


def port_acceptance(source_ok, independent, torch_check, original_norm, partitions, margin_ok):
    """Require the actual main-path protection drift as well as independent checks."""
    protection = partitions['protection']
    gates = {
        'proposal_accepted': source_ok is True,
        'stored_effective_row_accepted': independent['accepted_stored_effective_row'] is True,
        'independent_torch_row_accepted': torch_check['accepted_cpu_torch_row_path'] is True,
        'training_margin_accepted': margin_ok is True,
        'original_norm_accepted': original_norm['original_profile_accepted'] is True,
        'main_path_scorer_protection': protection['scorer_change_max_abs'] <= 1e-5,
        'main_path_action_protection': protection['action_change_max_abs'] <= 1e-5,
        'main_path_price_argmax_preserved': protection['price_argmax_flip_count'] == 0,
        'main_path_action_argmax_preserved': protection['action_argmax_flip_count'] == 0,
    }
    return all(gates.values()), gates


def f32_logits(features, base, bias, a, b):
    h, w, bias, a, b = map(tensor, (features, base, bias, a, b))
    with torch.no_grad(), torch.autocast(device_type="cpu", enabled=False):
        result = torch.cat([F.linear(row[None], w, bias) +
                            F.linear(F.linear(row[None], a), b) for row in h], 0)
    output = result.squeeze(-1).numpy()
    if not np.isfinite(output).all():
        raise ValueError("Nonfinite scorer output")
    return output


def action_logits_single(pooled, price, heads, prefix):
    """Frozen Laya action suffix, including PRICE-derived confidence changes."""
    p = torch.softmax(tensor(price), -1)
    top = p.topk(2, -1).values
    k = torch.full((len(p),), 7.0)
    entropy = -(p * torch.log(p.clamp_min(1e-9))).sum(-1) / torch.log(k)
    stats = torch.stack((top[:, 0], top[:, 0]-top[:, 1], entropy, k/255.0), -1)
    inputs = torch.cat((tensor(pooled), stats), -1)
    with torch.no_grad(), torch.autocast(device_type="cpu", enabled=False):
        h = F.gelu(F.linear(inputs, tensor(heads['base_act_head0_weight']),
                           tensor(heads['base_act_head0_bias'])))
        a, b = tensor(heads[prefix+'act_head2_A']), tensor(heads[prefix+'act_head2_B'])
        result = F.linear(h, tensor(heads['base_act_head2_weight']), tensor(heads['base_act_head2_bias']))
        result = result + F.linear(F.linear(h[:, :64], a), b)
    output = result.numpy()
    if not np.isfinite(output).all():
        raise ValueError('Nonfinite action suffix')
    return output


def action_logits(pooled, price, heads, prefix):
    return np.concatenate([action_logits_single(pooled[i:i+1], price[i:i+1], heads, prefix)
                           for i in range(len(price))], axis=0)


def original_norm_gate(base, pa, pb, na, nb, parent_norms):
    before = (tensor(base)+tensor(pb)@tensor(pa)).double()
    after = (tensor(base)+tensor(nb)@tensor(na)).double()
    difference = after-before
    squared = float(torch.sum(difference*difference))
    layer = (squared/float(parent_norms[1]))**.5
    total = (squared/float(sum(parent_norms.tolist())))**.5
    return {'delta_squared': squared, 'scorer3_relative_l2': layer,
            'global_relative_l2': total, 'original_profile_accepted':
            math.isfinite(layer) and math.isfinite(total) and layer <= .005 and total <= .0025,
            'semantics': 'original norm_report Python (delta_squared / parent_base_squared)**.5'}


def batch_one_port_check(base, pa, pb, na, nb, bias, k, h, targets, cap):
    checks = []
    for sample in range(32):
        ki = sample % 16
        report, _ = torch_port_check(base, pa, pb, na, nb, bias,
            k[:, ki*7:(ki+1)*7], h[:, sample*7:(sample+1)*7],
            targets[:, sample*7:(sample+1)*7], 1e-5, 1e-5, cap)
        checks.append(report)
    return {'accepted_cpu_torch_row_path': all(x['accepted_cpu_torch_row_path'] for x in checks),
        'protection_max_abs': max(x['protection_max_abs'] for x in checks),
        'write_max_abs': max(x['write_max_abs'] for x in checks),
        'merged_weight_delta_frobenius_f64': checks[0]['merged_weight_delta_frobenius_f64'],
        'torch_version': torch.__version__, 'sample_batch': 1, 'choice_count': 7,
        'scope': 'independent three-F.linear row checks; complete model prefix is frozen',
        'full_model_forward_checked': False}


def metrics(price, action, labels):
    log_p = torch.log_softmax(tensor(price).double(), -1).numpy()
    p = np.exp(log_p)
    prediction, act = price.argmax(-1), action.argmax(-1)
    truth = np.eye(7)[labels]
    return {'samples': len(labels), 'correct': int(np.sum(prediction == labels)),
            'mean_nll': float(-log_p[np.arange(len(labels)), labels].mean()),
            'mean_multiclass_brier': float(np.sum((p-truth)**2, axis=1).mean()),
            'metric_precision': 'FP64 log_softmax of actual FP32 runtime logits',
            'act_count': int(np.sum(act == 0)),
            'mean_prediction_decision_cost': float(np.mean(
                3.0*((act == 0) & (prediction != labels)) + .5*(act == 1))),
            'cost_scope': 'ACT error=3; ESCALATE=0.5; neither trading profit nor global NDU'}


def max_error(left, right):
    left, right = np.asarray(left, dtype=float), np.asarray(right, dtype=float)
    if left.shape != right.shape or not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError('Comparison requires finite arrays with exactly equal shape')
    difference = left-right
    if not np.isfinite(difference).all():
        raise ValueError('Nonfinite comparison difference')
    return float(np.max(np.abs(difference), initial=0.0))


def serializable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.bool_, np.integer, np.floating)):
        return value.item()
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]
    return value


def run():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    root = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    protocol = strict_json((root/'experiment_protocol.json').read_bytes())
    if protocol['schema'] != 'pft.real-checkpoint-fixed-feature.v2':
        raise ValueError('Protocol schema changed')
    if protocol['independent_evaluation_qualified'] is not False:
        raise ValueError('This data freeze has no qualified independent evaluation')
    if protocol['margin'] != .01 or protocol['numerical_atol'] != 1e-5:
        raise ValueError('Frozen numerical target changed')
    for name, expected in protocol['source_files_sha256'].items():
        if Path(name).name != name or hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest() != expected:
            raise ValueError('Frozen numerical source differs')
    heads = verified_npz(root, 'head_weights.private.npz', protocol)
    validate_heads(heads)
    base, bias = heads['base_scorer3_weight'], heads['base_scorer3_bias']
    if base.shape != (1, 768) or bias.shape != (1,):
        raise ValueError('Not the pinned scorer3 port')
    reports, proposals = {}, {}
    for parent in ('configured_parent', 'latest_retained'):
        prefix = parent+'__'
        data = verified_npz(root, parent+'.features.private.npz', protocol)
        parent_binding = validate_parent(parent, data, heads, protocol)
        pa, pb = heads[prefix+'scorer3_A'], heads[prefix+'scorer3_B']
        norms = heads[prefix+'parent_layer_base_squared']
        if norms.shape != (3,) or np.any(norms <= 0):
            raise ValueError('Parent norm inventory is invalid')
        merged = tensor(base) + tensor(pb) @ tensor(pa)
        if not np.array_equal(merged.numpy(), heads[prefix+'parent_scorer3_merged_weight']):
            raise ValueError('Actual restored parent scorer merged row differs')
        actual_squared = float(torch.sum(merged.double()*merged.double()))
        if actual_squared != float(norms[1]):
            raise ValueError('Actual scorer parent norm differs from norm inventory')
        cap = min(.005*math.sqrt(float(norms[1])), .0025*math.sqrt(float(norms.sum())))
        h3, k3, labels = data['training_features'], data['protection_features'], data['training_labels']
        if h3.shape != (32, 7, 768) or k3.shape != (16, 7, 768):
            raise ValueError('Frozen construction dimensions changed')
        if labels.shape != (32,) or labels.dtype.kind not in 'iu' or np.any(labels < 0) or np.any(labels >= 7):
            raise ValueError('Training labels must be in-range integers')
        h, k = h3.reshape(-1, 768).T, k3.reshape(-1, 768).T
        replay, baseline = {}, {}
        for partition in ('training', 'protection', 'development'):
            f = data[partition+'_features']
            if f.ndim != 3 or f.shape[1:] != (7, 768):
                raise ValueError('Invalid actual feature shape')
            old = f32_logits(f, base, bias, pa, pb)
            old_action = action_logits(data[partition+'_pooled'], old, heads, prefix)
            pe, ae = max_error(old, data[partition+'_logits']), max_error(old_action, data[partition+'_action_logits'])
            replay[partition] = {'scorer_max_abs': pe, 'action_max_abs': ae}
            if pe > 1e-5 or ae > 1e-5:
                raise ValueError('Original full-forward replay mismatch: '+parent+'/'+partition)
            baseline[partition] = old, old_action
        ideal_parent = base.astype(float) + pb.astype(float) @ pa.astype(float)
        ideal_logits = (ideal_parent @ h + bias.astype(float)[:, None]).reshape(32, 7)
        target = baseline['training'][0].astype(float).copy()
        for i, label in enumerate(labels):
            target[i, label] = max(target[i, label], float(np.delete(target[i], label).max())+.01)
        policy = Policy(0.0, 1e-12, 1e-5, 1e-5, cap)
        parent_report = {'full_forward_replay': replay, 'update_norm_max': cap,
            'candidate_id': parent_binding['candidate_id'],
            'original_parent_tensor_mask': parent_binding['parent_tensor_mask'],
            'parent_layer_base_squared': norms.tolist(),
            'ideal_vs_actual_parent_max_abs': max_error(ideal_logits, baseline['training'][0]),
            'baseline_training': metrics(*baseline['training'], labels), 'methods': {}}
        parent_report['exact_ideal_row_necessary_condition'] = necessary_row_budget(
            h3, labels, base, pa, pb, cap)
        begun = time.perf_counter()
        equality = row_candidate(base, pa, pb, bias, k, h, target.reshape(1, -1), policy)
        methods = [('equality', equality['A_f32'], equality['B_f32'], equality['report'], time.perf_counter()-begun)]
        differences, bounds, _ = choice_constraints(h3, labels, ideal_parent[0], .01)
        begun = time.perf_counter()
        margin = solve_minimum_norm(differences, bounds, k, cap,
            NumericalPolicy(protection_absolute=1e-5, constraint_absolute=1e-5,
                            stationarity_absolute=1e-7, gap_absolute=1e-7))
        margin_seconds = time.perf_counter()-begun
        delta = margin.pop('delta', None)
        margin.pop('dual', None)
        if delta is None:
            parent_report['methods']['margin'] = {'proposal': margin, 'accepted_port': False,
                'candidate_constructed': False, 'solve_wall_seconds': margin_seconds}
        else:
            ma = (pb.astype(float) @ pa.astype(float) + delta[None, :]).astype(np.float32)
            methods.append(('margin', ma, np.ones((1, 1), dtype=np.float32), margin, margin_seconds))
        # Both accepted and rejected finite proposals are diagnosed and retained.
        # No proposal is installed into a live model or presented as adopted.
        for method, na, nb, proposal, solve_seconds in methods:
            if not np.isfinite(na).all() or not np.isfinite(nb).all():
                parent_report['methods'][method] = {'accepted_port': False, 'candidate_constructed': False,
                    'reason': 'nonfinite serialized factors', 'proposal': proposal}
                continue
            expected = (target.reshape(1, -1) if method == 'equality' else
                ((base.astype(float)+nb.astype(float)@na.astype(float)) @ h + bias[:, None]))
            independent = check_factors(base, pa, pb, na, nb, bias, k, h, expected, 1e-5, 1e-5, cap)
            torch_check = batch_one_port_check(base, pa, pb, na, nb, bias, k, h, expected, cap)
            original_norm = original_norm_gate(base, pa, pb, na, nb, norms)
            partitions = {}
            for partition in ('training', 'protection', 'development'):
                new = f32_logits(data[partition+'_features'], base, bias, na, nb)
                new_action = action_logits(data[partition+'_pooled'], new, heads, prefix)
                partitions[partition] = {'scorer_change_max_abs': max_error(new, baseline[partition][0]),
                    'action_change_max_abs': max_error(new_action, baseline[partition][1]),
                    'price_argmax_flip_count': int(np.sum(new.argmax(-1) != baseline[partition][0].argmax(-1))),
                    'action_argmax_flip_count': int(np.sum(new_action.argmax(-1) != baseline[partition][1].argmax(-1))),
                    'independent_evaluation_qualified': False}
                if partition == 'training':
                    partitions[partition]['metrics'] = metrics(new, new_action, labels)
                    margins = [new[i, label]-np.delete(new[i], label).max() for i, label in enumerate(labels)]
                    partitions[partition]['minimum_label_margin'] = float(min(margins))
                    margin_ok = bool(min(margins) >= .01-1e-5)
            source_ok = (proposal.get('accepted_float64_proposal') is True if method == 'equality'
                else proposal.get('status') in ('NUMERICALLY_VERIFIED_CANDIDATE', 'ALREADY_SATISFIED'))
            accepted, acceptance_gates = port_acceptance(source_ok, independent, torch_check,
                original_norm, partitions, margin_ok)
            parent_report['methods'][method] = {'proposal': proposal, 'independent': independent,
                'torch': torch_check, 'original_norm_gate': original_norm,
                'partitions': partitions, 'accepted_port': accepted,
                'acceptance_gates': acceptance_gates,
                'candidate_constructed': True, 'solve_wall_seconds': solve_seconds,
                'production_adopted': False, 'independent_utility_qualified': False}
            for short, source_name in (
                    ('scorer1_A', 'model.scorer.1.A'), ('scorer1_B', 'model.scorer.1.B'),
                    ('act_head2_A', 'model.act_head.2.A'), ('act_head2_B', 'model.act_head.2.B')):
                if source_name in parent_binding['parent_tensor_mask']:
                    proposals[parent+'__'+method+'__'+short] = heads[prefix+short]
            proposals[parent+'__'+method+'__scorer3_A'] = na
            proposals[parent+'__'+method+'__scorer3_B'] = nb
            proposals[parent+'__'+method+'__tensor_mask'] = heads[prefix+'parent_tensor_mask']
        reports[parent] = parent_report
    np.savez('PROPOSALS.npz', **proposals)
    result = {'schema': 'pft.real-checkpoint-fixed-feature-result.v2',
        'scope': 'real checkpoint row/action suffix; historical development data',
        'torch_version': torch.__version__, 'numpy_version': np.__version__,
        'parent_results': reports, 'independent_evaluation_qualified': False,
        'new_encoder_forwards_in_this_cloud_run': 0,
        'real_full_forward_source': protocol['feature_extraction_identity'],
        'production_adopted': False, 'effective_weights_from_real_checkpoint': True,
        'through_result_cpu_seconds': time.process_time()-START_CPU,
        'through_result_wall_seconds': time.perf_counter()-START_WALL,
        'max_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    Path('RESULT.json').write_text(json.dumps(serializable(result), ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'completed': True, 'parents': list(reports),
        'accepted_ports': sum(int(m['accepted_port']) for p in reports.values() for m in p['methods'].values()),
        'independent_evaluation_qualified': False, 'production_adopted': False}))


if __name__ == '__main__':
    try:
        run()
    except Exception as error:
        Path('RESULT.json').write_text(json.dumps({
            'schema': 'pft.real-checkpoint-fixed-feature-result.v2', 'status': 'FAILED',
            'error_type': type(error).__name__, 'error': str(error),
            'production_adopted': False, 'independent_evaluation_qualified': False,
            'through_failure_cpu_seconds': time.process_time()-START_CPU,
            'through_failure_wall_seconds': time.perf_counter()-START_WALL,
        }, indent=2, allow_nan=False)+'\n')
        if not Path('PROPOSALS.npz').exists():
            np.savez('PROPOSALS.npz')
        traceback.print_exc()
        raise
