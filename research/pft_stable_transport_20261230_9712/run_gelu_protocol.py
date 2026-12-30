"""Frozen historical-training GELU shadow: cumulative normalized physical budgets.

No candidate runs on import. CLI fitting requires independently supplied source,
protocol and input seals. Every planned candidate and rejected line-search trial
is retained. Native Torch replay is a separate stage and no winner is selected.
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import platform
import resource
import sys
import time
import numpy as np
import scipy
from scipy.special import logsumexp


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def center(value):
    return value - value.mean(axis=1, keepdims=True)


def weighted_squared(value, masses):
    shape = (len(masses),) + (1,) * (value.ndim - 1)
    return float(np.sum(masses.reshape(shape) * value ** 2) / value.shape[1])


def cost(started):
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {'wall_seconds_after_import': time.perf_counter() - started,
            'process_cpu_seconds': usage.ru_utime + usage.ru_stime,
            'process_peak_rss_kib': usage.ru_maxrss}


def load_verified(args):
    if sha(args.source_manifest) != args.source_manifest_sha256 or sha(args.protocol) != args.protocol_sha256:
        raise ValueError('source or protocol seal changed')
    sources = json.loads(args.source_manifest.read_text())
    verified = set()
    for record in sources['files']:
        path = (args.source_root / record['path']).resolve()
        path.relative_to(args.source_root.resolve())
        if sha(path) != record['sha256']:
            raise ValueError('frozen source file changed: ' + record['path'])
        verified.add(path)
    if Path(__file__).resolve() not in verified:
        raise ValueError('this fitting runner is not in the source seal')
    protocol = json.loads(args.protocol.read_text())
    if sha(args.input_manifest) != protocol['input_manifest_sha256'] or sha(args.inputs) != protocol['input_sha256']:
        raise ValueError('frozen input identity changed')
    manifest = json.loads(args.input_manifest.read_text())
    with np.load(args.inputs, allow_pickle=False) as archive:
        values = {key: archive[key].copy() for key in archive.files}
    if set(values) != set(manifest['arrays']):
        raise ValueError('input array coverage changed')
    for key, array in values.items():
        record = manifest['arrays'][key]
        if (list(array.shape) != record['shape'] or str(array.dtype) != record['dtype']
                or array_sha(array) != record['sha256'] or not np.isfinite(array).all()):
            raise ValueError('input array identity changed: ' + key)
        array.flags.writeable = False
    for group, slot in zip(manifest['groups'], values['target_slots'], strict=True):
        if group['slot_to_semantic'][int(slot)] != group['target_semantic_class'] or not group['historical_TRAIN_selection_exposed']:
            raise ValueError('historical target semantic binding changed')
    sys.path.insert(0, str(args.source_root))
    for name in ['gelu_scorer', 'shared_scorer', 'stable_transport']:
        module = importlib.import_module('tools.parameter_field.' + name)
        if Path(module.__file__).resolve() not in verified:
            raise ValueError('imported numerical module is outside the source seal: ' + name)
    return protocol, manifest, values


def reference_logits(data, a1, a3):
    """F64 scorer block; H1 is fixed captured input, not a new encoder forward."""
    from tools.parameter_field.gelu_scorer import gelu_exact
    z = data['h1'] @ data['base_w1'].T + data['base_b1']
    z[:, :, :4] += data['h1'] @ a1.T @ data['b1'].T
    head = data['base_w3'] + (data['b3'] @ a3)[0]
    return gelu_exact(z) @ head + float(data['bias']), z


def prepare(data, protocol):
    from tools.parameter_field.gelu_scorer import build_gelu_scorer, gelu_exact
    groups, candidates, width = data['h1'].shape
    if (groups, candidates) != (protocol['groups'], protocol['candidates_per_group']):
        raise ValueError('group dimensions disagree')
    if (data['a1'].shape != (2, width) or data['b1'].shape != (4, 2)
            or data['a3'].shape != (1, width) or data['b3'].shape != (1, 1) or data['b3'][0, 0] == 0):
        raise ValueError('original LoRA dimensions or head factor disagree')
    for key in ['a1', 'b1', 'a3', 'b3', 'h1', 'marker_m', 'captured_h3', 'captured_logits', 'native_z']:
        if not np.array_equal(data[key], data[key].astype(np.float32).astype(np.float64)):
            raise ValueError('original native input is not exactly F32-representable: ' + key)
    expected = np.full((groups, candidates), .1 / (candidates - 1))
    slots = data['target_slots']
    if slots.shape != (groups,) or not np.issubdtype(slots.dtype, np.integer) or np.any((slots < 0) | (slots >= candidates)):
        raise ValueError('target slots disagree')
    expected[np.arange(groups), slots] = .9
    if not np.allclose(data['targets'], np.log(expected), atol=1e-14, rtol=0):
        raise ValueError('fixed target probabilities disagree')
    baseline, z = reference_logits(data, data['a1'], data['a3'])
    hidden = gelu_exact(z)
    for left, right in [(z[:, :, :4], data['z4']), (hidden, data['h3'])]:
        if not np.allclose(left, right, atol=1e-12, rtol=1e-12):
            raise ValueError('supplied F64 reference does not match full stored parameters')
    physical_head = data['base_w3'] + (data['b3'] @ data['a3'])[0]
    if float(data['bias']) != float(data['base_b3'][0]):
        raise ValueError('shared scalar bias differs from the original stored bias')
    if not np.allclose(physical_head, data['head'], atol=1e-14, rtol=1e-12):
        raise ValueError('physical head identity mismatch')
    body_scale = float(np.linalg.norm(data['base_w1'][:4] + data['b1'] @ data['a1']))
    head_scale = float(np.linalg.norm(physical_head))
    for key, actual in [('body_scale', body_scale), ('head_scale', head_scale)]:
        if actual <= 0 or not np.isclose(actual, protocol[key], atol=1e-14, rtol=1e-12) or not np.isclose(actual, data[key], atol=1e-14, rtol=1e-12):
            raise ValueError('fixed normalization scale disagrees: ' + key)
    model = build_gelu_scorer(data['h1'].reshape(-1, width), z[:, :, :4].reshape(-1, 4),
        hidden.reshape(-1, width), data['b1'], data['a1'], physical_head, bias=float(data['bias']))
    body_count = int(np.prod(model.body_shape))
    scales = np.r_[np.full(body_count, body_scale), np.full(model.vh.shape[1], head_scale)]
    masses = np.asarray(protocol['group_masses'], dtype=np.float64)
    if masses.shape != (groups,) or not np.isfinite(masses).all() or np.any(masses <= 0):
        raise ValueError('group masses must be positive and finite')
    initial_j = model.evaluate(model.pack(), jacobian=True).jacobian * scales
    ridge_scale = weighted_squared(center(initial_j.reshape(groups, candidates, -1)), masses) / model.parameter_count
    if not np.isfinite(ridge_scale) or ridge_scale <= 0:
        raise ValueError('initial full joint Jacobian has no finite positive regularization scale')
    return model, scales, masses, ridge_scale, baseline


def objective(logits, targets, u, ridge, masses):
    return .5 * weighted_squared(center(logits - targets), masses) + .5 * ridge * float(u @ u)


def metrics(logits, targets, slots, masses):
    if not np.isfinite(logits).all():
        raise ValueError('cannot serialize metrics for nonfinite logits')
    logp = logits - logsumexp(logits, axis=1, keepdims=True)
    correct = np.argmax(logits, axis=1) == slots
    return {'centered_target_rmse': float(np.sqrt(weighted_squared(center(logits - targets), masses))),
        'mean_target_slot_nll': float(np.mean(-logp[np.arange(len(slots)), slots])),
        'target_distribution_kl_mean': float(np.mean(np.sum(np.exp(targets) * (targets - logp), axis=1))),
        'correct_groups': int(correct.sum()), 'group_count': len(slots),
        'per_group_target_slot_nll': (-logp[np.arange(len(slots)), slots]).tolist(),
        'argmax_slots': np.argmax(logits, axis=1).tolist()}


def optimize_candidate(model, scales, targets, masses, family, radius, ridge, protocol, *, trace=None):
    from tools.parameter_field.shared_scorer import solve_shared_scorer
    groups, candidates = targets.shape
    body_count = int(np.prod(model.body_shape))
    active = {'joint': np.arange(model.parameter_count), 'body_only': np.arange(body_count),
              'head_only': np.arange(body_count, model.parameter_count)}[family]
    u = np.zeros(model.parameter_count)
    trace = [] if trace is None else trace
    inner_radius = radius * protocol['optimization_radius_fraction']
    stop = 'iteration_limit'
    for iteration in range(protocol['max_steps']):
        record = {'iteration': iteration + 1, 'line_search': [], 'accepted': False}
        trace.append(record)
        evaluated = model.evaluate(scales * u, jacobian=True)
        f = evaluated.logits.reshape(groups, candidates)
        j = (evaluated.jacobian * scales).reshape(groups, candidates, -1)
        before = objective(f, targets, u, ridge, masses)
        linear_target = targets - f + np.einsum('gkp,p->gk', j, u)
        proposal = np.zeros_like(u)
        solved = solve_shared_scorer(j[:, :, active], linear_target, np.zeros(len(active)), ridge=ridge,
            radius=inner_radius, group_weights=masses, storage_dtype='float64',
            budget_atol=protocol['stored_budget_atol'], budget_rtol=protocol['stored_budget_rtol'])
        proposal[active] = solved.weight
        step = proposal - u
        record.update(before_objective=before, proposal_norm=float(np.linalg.norm(proposal)),
                      proposal_step_norm=float(np.linalg.norm(step)))
        if record['proposal_step_norm'] <= protocol['step_tolerance']:
            stop = 'step_tolerance'; break
        threshold = protocol['descent_threshold'] * max(1., before)
        for power in protocol['line_search_powers']:
            attempt = {'power': power, 'alpha': 2. ** (-power), 'accepted': False}
            record['line_search'].append(attempt)
            delta = (2. ** (-power)) * step
            trial = u + delta
            linear = f + np.einsum('gkp,p->gk', j, delta)
            linear_objective = objective(linear, targets, trial, ridge, masses)
            epsilon = model.remainder_bounds(scales * u, scales * delta)['raw_bounds'].reshape(groups, candidates)
            remainder_norm = float(np.sqrt(weighted_squared(epsilon, masses)))
            linear_residual_norm = float(np.sqrt(weighted_squared(center(linear - targets), masses)))
            lower = before - linear_objective - linear_residual_norm * remainder_norm - .5 * remainder_norm ** 2
            actual_logits = model.evaluate(scales * trial).logits.reshape(groups, candidates)
            after = objective(actual_logits, targets, trial, ridge, masses)
            accept = bool(np.isfinite(after) and before - after > 0 and lower > threshold)
            attempt.update(cumulative_u_norm=float(np.linalg.norm(trial)), actual_objective=after,
                actual_decrease=before - after, predicted_decrease=before - linear_objective,
                analytic_decrease_lower_bound=lower, raw_remainder_weighted_norm_bound=remainder_norm,
                threshold=threshold, accepted=accept)
            if accept:
                u = trial; record['accepted'] = True; break
        if not record['accepted']:
            stop = 'no_positive_descent_bound'; break
    return u, trace, stop


def export_parameters(model, scales, u, data, radius, protocol):
    body, head = model.unpack(scales * u)
    old_a1, old_a3 = data['a1'].astype(np.float32), data['a3'].astype(np.float32)
    body_zero, head_zero = not np.any(body), not np.any(head)
    a1 = old_a1.copy() if body_zero else (data['a1'] + np.linalg.solve(model.rb, body @ model.v.T)).astype(np.float32)
    desired_head = model.head + model.vh @ head
    a3 = old_a3.copy() if head_zero else ((desired_head - data['base_w3']) / data['b3'][0, 0])[None, :].astype(np.float32)
    if not np.isfinite(a1).all() or not np.isfinite(a3).all():
        raise ValueError('candidate storage is nonfinite')
    body_delta = data['b1'] @ (a1.astype(np.float64) - old_a1.astype(np.float64))
    head_delta = (data['b3'] @ (a3.astype(np.float64) - old_a3.astype(np.float64)))[0]
    stored_norm = float(np.hypot(np.linalg.norm(body_delta) / protocol['body_scale'],
                                 np.linalg.norm(head_delta) / protocol['head_scale']))
    limit = radius + protocol['stored_budget_atol'] + protocol['stored_budget_rtol'] * radius
    return a1, a3, {'declared_radius': radius, 'stored_normalized_physical_norm': stored_norm,
        'stored_budget_limit': limit, 'stored_budget_passed': stored_norm <= limit,
        'body_physical_update_norm': float(np.linalg.norm(body_delta)), 'head_physical_update_norm': float(np.linalg.norm(head_delta)),
        'body_coordinates_zero': body_zero, 'head_coordinates_zero': head_zero,
        'zero_body_bytes_preserved': bool(np.array_equal(a1.view(np.uint32), old_a1.view(np.uint32))) if body_zero else None,
        'zero_head_bytes_preserved': bool(np.array_equal(a3.view(np.uint32), old_a3.view(np.uint32))) if head_zero else None,
        'merged_head_baseline_cast_norm_not_used_as_budget_center': float(np.linalg.norm(data['head'].astype(np.float32).astype(np.float64) - data['head'])),
        'original_lora_storage_cast_norms': {key: float(np.linalg.norm(data[key].astype(np.float32).astype(np.float64)-data[key]))
                                            for key in ['a1', 'b1', 'a3', 'b3']},
        'physical_budget_center': 'Original stored A1/A3 with fixed original B1/B3, not a reencoded merged head'}


def parser():
    p = argparse.ArgumentParser()
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--input-manifest', type=Path, required=True)
    p.add_argument('--protocol', type=Path, required=True)
    p.add_argument('--protocol-sha256', required=True)
    p.add_argument('--source-manifest', type=Path, required=True)
    p.add_argument('--source-manifest-sha256', required=True)
    p.add_argument('--source-root', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    return p


def main():
    args = parser().parse_args(); started = time.perf_counter()
    protocol, manifest, data = load_verified(args)
    model, scales, masses, ridge_scale, baseline = prepare(data, protocol)
    args.out.mkdir(parents=True, exist_ok=True)
    result_path, archive_path = args.out / 'GELU_F64_RESULTS.json', args.out / 'GELU_CANDIDATES.private.npz'
    if result_path.exists() or archive_path.exists():
        raise ValueError('preserve previous results; use a fresh output directory for an unchanged retry')
    records, arrays = [], {}
    result = {'schema': 'hepta.gelu.frozen_fit.v1', 'complete': False, 'input_sha256': protocol['input_sha256'],
        'protocol_sha256': args.protocol_sha256, 'source_manifest_sha256': args.source_manifest_sha256,
        'population': protocol['population'], 'unique_historical_examples': manifest['unique_historical_samples'],
        'full_joint_coordinate_count': model.parameter_count, 'initial_joint_ridge_scale': ridge_scale,
        'model_diagnostics': model.diagnostics, 'baseline': metrics(baseline, data['targets'], data['target_slots'], masses),
        'records': records, 'candidate_selection_performed': False, 'production_writes': 0,
        'native_float32_verified_in_this_stage': False, 'interval_rounding_verified': False,
        'numpy': np.__version__, 'scipy': scipy.__version__, 'python': platform.python_version()}
    full_body = data['base_w1'][:4] + data['b1'] @ data['a1']
    result['merged_body_baseline_cast_norm_not_used_as_budget_center'] = float(np.linalg.norm(full_body.astype(np.float32).astype(np.float64)-full_body))
    for family in protocol['families']:
        for radius in protocol['radii']:
            for eta in protocol['etas']:
                cid = f'{family}_r{radius:g}_eta{eta:g}'; tick = time.perf_counter()
                row = {'id': cid, 'family': family, 'radius': radius, 'eta': eta, 'ridge': eta * ridge_scale}
                trace = []
                try:
                    u, trace, stop = optimize_candidate(model, scales, data['targets'], masses, family, radius, row['ridge'], protocol, trace=trace)
                    a1, a3, storage = export_parameters(model, scales, u, data, radius, protocol)
                    ideal = model.evaluate(scales * u).logits.reshape(data['targets'].shape)
                    replay, _ = reference_logits(data, a1.astype(np.float64), a3.astype(np.float64))
                    arrays.update({cid+'__u': u, cid+'__a1': a1, cid+'__a3': a3,
                                   cid+'__ideal_logits': ideal, cid+'__stored_f64_logits': replay})
                    row.update(status='exported', stop_reason=stop, trace=trace, accepted_steps=sum(x['accepted'] for x in trace),
                        cumulative_coordinate_norm=float(np.linalg.norm(u)), storage=storage,
                        ideal_f64=metrics(ideal, data['targets'], data['target_slots'], masses),
                        stored_f64=metrics(replay, data['targets'], data['target_slots'], masses),
                        max_abs_ideal_vs_stored_f64=float(np.max(np.abs(ideal-replay))),
                        candidate_array_sha256={'a1': array_sha(a1), 'a3': array_sha(a3), 'u': array_sha(u)})
                except Exception as error:
                    row.update(status='failed', error_type=type(error).__name__, error=str(error), trace=trace)
                row['wall_seconds'] = time.perf_counter()-tick; records.append(row); write_json(result_path, result)
    if len(records) != protocol['candidate_count']:
        raise ValueError('planned candidate coverage mismatch')
    np.savez_compressed(archive_path, **arrays)
    unchanged = (sha(args.inputs) == protocol['input_sha256'] and sha(args.protocol) == args.protocol_sha256
                 and sha(args.input_manifest) == protocol['input_manifest_sha256'])
    unchanged = unchanged and sha(args.source_manifest) == args.source_manifest_sha256
    for item in json.loads(args.source_manifest.read_text())['files']:
        unchanged = unchanged and sha(args.source_root / item['path']) == item['sha256']
    if not unchanged:
        raise ValueError('frozen inputs or sources changed during execution')
    result.update(complete=True, candidate_archive_sha256=sha(archive_path), cost=cost(started),
        input_and_source_bytes_unchanged=True, exported_candidates=sum(r['status'] == 'exported' for r in records),
        failed_candidates=sum(r['status'] == 'failed' for r in records))
    write_json(result_path, result)
    write_json(args.out / 'GELU_FIT_SEAL.json', {'schema': 'hepta.gelu.fit_seal.v1',
        'input_sha256': protocol['input_sha256'], 'protocol_sha256': args.protocol_sha256,
        'source_manifest_sha256': args.source_manifest_sha256, 'results_sha256': sha(result_path),
        'candidate_archive_sha256': sha(archive_path), 'all_planned_candidates_recorded': len(records),
        'no_selection_performed': True})
    print(json.dumps({'complete': True, 'record_count': len(records), 'results_sha256': sha(result_path),
                      'candidate_archive_sha256': sha(archive_path), 'cost': result['cost']}))


if __name__ == '__main__':
    main()
