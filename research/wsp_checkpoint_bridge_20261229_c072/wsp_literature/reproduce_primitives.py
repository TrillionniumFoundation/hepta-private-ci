"""Official WSP primitive reproduction. Synthetic data only, no trader result."""
from __future__ import annotations
import json, pathlib, sys, time
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'vendor'))
from wsp_toolkit.linear_patch import nullspace_linear_patch, attention_head_patch
from wsp_toolkit.rank1_steer import residual_rank1_edit

def rel(a, b):
    return float(np.linalg.norm(a - b) / max(np.linalg.norm(b), 1e-12))

def linear_cases(seed):
    rng = np.random.default_rng(seed)
    d, o, n, k = 24, 4, 9, 12
    q, _ = np.linalg.qr(rng.normal(size=(d, d)))
    bg_basis = q[:, :k]
    bg = rng.normal(size=(64, k)) @ bg_basis.T
    bg_test = rng.normal(size=(128, k)) @ bg_basis.T
    edit = rng.normal(size=(n, d))
    target = rng.normal(size=(n, o))
    ret = nullspace_linear_patch(edit, target, bg, null_frac=0.5, ridge=1e-5)
    delta = ret['delta_w']
    rotations, _ = np.linalg.qr(rng.normal(size=(d, d)))
    rotated = nullspace_linear_patch(edit @ rotations, target, bg @ rotations,
                                    null_frac=0.5, ridge=1e-5)
    cases = [{
        'seed': seed, 'fixture': 'rank_deficient_background',
        'method': 'upstream_nullspace_fraction_half',
        'true_background_rank': int(np.linalg.matrix_rank(bg)),
        'edit_relative_error': rel(edit @ delta.T, target),
        'unseen_background_max_drift': float(np.max(np.abs(bg_test @ delta.T))),
        'rotation_relative_error': rel(rotated['delta_w'], delta @ rotations),
        'edit_rank': int(np.linalg.matrix_rank(delta)),
    }]
    fullbg = rng.normal(size=(96, d)) * np.geomspace(0.5, 2.0, d)
    fullbg_test = rng.normal(size=(128, d)) * np.geomspace(0.5, 2.0, d)
    for null_frac in (0.0, 0.35, 1.0):
        result = nullspace_linear_patch(edit, target, fullbg, null_frac=null_frac,
                                       ridge=1e-5)
        delta = result['delta_w']
        cases.append({
            'seed': seed, 'fixture': 'full_rank_background',
            'method': f'upstream_null_frac_{null_frac}',
            'true_background_rank': int(np.linalg.matrix_rank(fullbg)),
            'edit_relative_error': rel(edit @ delta.T, target),
            'unseen_background_mean_drift': float(np.mean(np.linalg.norm(fullbg_test @ delta.T, axis=1))),
            'unseen_background_max_drift': float(np.max(np.abs(fullbg_test @ delta.T))),
            'edit_rank': int(np.linalg.matrix_rank(delta)),
        })
    w = rng.normal(size=(10, 24)).astype(np.float32)
    hd = attention_head_patch(w, [1], n_heads=4, head_dim=6,
                              scale_factors=[0.0], mode='o_proj')
    outside = hd.copy(); outside[:, 6:12] = 0
    assert np.count_nonzero(outside) == 0
    assert np.array_equal((w + hd)[:, 6:12], np.zeros((10, 6), dtype=np.float32))
    assert cases[0]['unseen_background_max_drift'] < 1e-5
    assert cases[0]['rotation_relative_error'] < 1e-5
    return cases

def swiglu_forward(x, wg, wu, wd):
    gate = x @ wg.T
    silu = gate / (1.0 + np.exp(-np.clip(gate, -80, 80)))
    return (silu * (x @ wu.T)) @ wd.T

def steering_cases(seed):
    rng = np.random.default_rng(10000 + seed)
    d, m = 12, 24
    wg = rng.normal(size=(m, d)) / np.sqrt(d)
    wu = rng.normal(size=(m, d)) / np.sqrt(d)
    wd = rng.normal(size=(d, m)) / np.sqrt(m)
    direction = rng.normal(size=d); direction /= np.linalg.norm(direction)
    def states(count, offset):
        x = rng.normal(scale=0.3, size=(count, d)); x[:, 0] += offset
        return x
    pos, neg, bg = states(20, 2), states(20, -1), states(20, 0)
    test = {'failing': states(200, 2), 'clean': states(200, -1), 'background': states(200, 0)}
    result = residual_rank1_edit(pos, neg, bg, wg, wu, wd, direction,
                                alpha=0.1, target_norm=1.0)
    delta = result['delta_w']
    random_delta = rng.normal(size=delta.shape)
    random_delta *= np.linalg.norm(delta) / np.linalg.norm(random_delta)
    rows = []
    for label, change in [('upstream_rank1', delta), ('random_norm_matched', random_delta), ('no_edit', np.zeros_like(delta))]:
        row = {'seed': seed, 'method': label, 'fixture': 'synthetic_swiglu',
               'relative_weight_change': float(np.linalg.norm(change)/np.linalg.norm(wu)),
               'matrix_rank_at_tolerance_1e-5': int(np.linalg.matrix_rank(change, tol=1e-5))}
        for group, x in test.items():
            output_delta = swiglu_forward(x, wg, wu + change, wd) - swiglu_forward(x, wg, wu, wd)
            row[group + '_mean_target_projection'] = float(np.mean(output_delta @ direction))
            row[group + '_mean_output_drift'] = float(np.mean(np.linalg.norm(output_delta, axis=1)))
        rows.append(row)
    assert rows[0]['matrix_rank_at_tolerance_1e-5'] == 1
    return rows

def main():
    start = time.perf_counter()
    seeds = list(range(8))
    linear = [r for seed in seeds for r in linear_cases(seed)]
    steering = [r for seed in seeds for r in steering_cases(seed)]
    summary = {}
    for group, rows in [('linear', linear), ('steering', steering)]:
        summary[group] = {}
        for method in sorted({r['method'] for r in rows}):
            chosen = [r for r in rows if r['method'] == method]
            numbers = sorted({k for row in chosen for k, v in row.items()
                              if isinstance(v, (int, float)) and k != 'seed'})
            summary[group][method] = {
                k: {'mean': float(np.mean([r[k] for r in chosen])),
                    'min': float(np.min([r[k] for r in chosen])),
                    'max': float(np.max([r[k] for r in chosen]))}
                for k in numbers}
    out = {'status': 'completed', 'date': '2026-12-29',
           'kind': 'synthetic_primitive_reproduction',
           'scope': 'Exact upstream primitive execution; no original paper benchmark or trader checkpoint reproduced.',
           'seeds': seeds, 'numpy_version': np.__version__,
           'wall_seconds': time.perf_counter() - start,
           'source_receipts': json.loads((ROOT/'vendor_source_receipts.json').read_text()),
           'summary': summary, 'linear_cases': linear, 'steering_cases': steering}
    (ROOT/'primitive_reproduction_results.json').write_text(json.dumps(out, indent=2)+'\n')
    print(json.dumps({'status': out['status'], 'wall_seconds': out['wall_seconds'],
                      'cases': len(linear)+len(steering),
                      'true_nullspace_drift_max':summary['linear']['upstream_nullspace_fraction_half']['unseen_background_max_drift']['max'],
                      'default_fullrank_drift_mean':summary['linear']['upstream_null_frac_0.35']['unseen_background_mean_drift']['mean'],
                      'rank1_target_projection_mean':summary['steering']['upstream_rank1']['failing_mean_target_projection']['mean']}, indent=2))

if __name__ == '__main__':
    main()

