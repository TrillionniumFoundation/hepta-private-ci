#!/usr/bin/env python3
"""Small deterministic algebra experiments; not a model-quality benchmark.

Run: python rls_cell_math_check.py --output rls_cell_math_results.json
All arrays are tiny and all inputs are generated locally. No model downloads,
external compute, training service, repository writes, or scheduled work.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np


def stats(z, y, weights):
    return z.T @ (weights[:, None] * z), y.T @ (weights[:, None] * z)


def solve(h, b):
    return np.linalg.solve(h, b.T).T


def maxerr(a, b):
    return float(np.max(np.abs(a - b)))


def rls(z, y, weights, h0, b0, order):
    p = np.linalg.inv(h0)
    w = b0 @ p
    for idx in order:
        feature, target, weight = z[idx], y[idx], weights[idx]
        gain = weight * (p @ feature) / (1.0 + weight * feature @ p @ feature)
        w += np.outer(target - w @ feature, gain)
        p -= np.outer(gain, feature @ p)
    return w, p


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    results = {}

    # Non-IID partitions: sorted by first feature, with uneven shard sizes.
    merge_error = rls_error = covariance_error = posterior_error = 0.0
    for seed in range(16):
        rng = np.random.default_rng(seed)
        x = rng.normal(size=(137, 5))
        z = np.c_[x, np.ones(len(x))]
        y = rng.normal(size=(len(x), 3))
        weights = np.exp(rng.normal(scale=.6, size=len(x)))
        w0 = rng.normal(size=(3, z.shape[1]))
        h0 = np.diag(np.linspace(.4, 1.5, z.shape[1]))
        # A general information prior also represents quantized anchor targets.
        b0 = w0 @ h0 + rng.normal(scale=.001, size=w0.shape)
        s, t = stats(z, y, weights)
        h, b = h0 + s, b0 + t
        expected = solve(h, b)
        order = np.argsort(x[:, 0])
        parts = [order[:11], order[11:73], order[73:121], order[121:]]
        partials = [stats(z[q], y[q], weights[q]) for q in parts]
        sm = sum(q[0] for q in partials)
        tm = sum(q[1] for q in partials)
        merged = solve(h0 + sm, b0 + tm)
        merge_error = max(merge_error, maxerr(expected, merged))
        hi = [h0 + q[0] for q in partials]
        bi = [b0 + q[1] for q in partials]
        hm = sum(hi) - (len(hi) - 1) * h0
        bm = sum(bi) - (len(bi) - 1) * b0
        posterior_error = max(posterior_error, maxerr(expected, solve(hm, bm)))
        for perm in (np.arange(len(z)), rng.permutation(len(z)), order[::-1]):
            wr, pr = rls(z, y, weights, h0, b0, perm)
            rls_error = max(rls_error, maxerr(expected, wr))
            covariance_error = max(covariance_error, maxerr(np.linalg.inv(h), pr))
    assert max(merge_error, rls_error, covariance_error, posterior_error) < 1e-12
    results['weighted_non_iid_equivalence'] = {
        'seeds': 16, 'samples': 137, 'features_including_bias': 6,
        'outputs': 3, 'shards': 4, 'rls_orders_per_seed': 3,
        'max_batch_vs_sufficient_stat_merge_error': merge_error,
        'max_batch_vs_common_base_subtraction_error': posterior_error,
        'max_batch_vs_rls_error': rls_error,
        'max_inverse_covariance_error': covariance_error,
    }

    # Minimal 1D two-client counterexample, lambda=1, prior=0.
    h1, b1, h2, b2 = 2., 1., 5., 0.
    pooled_w = (b1 + b2) / (h1 + h2 - 1)
    results['scalar_wrong_merges'] = {
        'client_rows': [[1., 1.], [2., 0.]],
        'local_weights': [b1/h1, b2/h2],
        'correct_pooled_weight': pooled_w,
        'wrong_equal_count_average_delta': (b1/h1 + b2/h2)/2,
        'wrong_sum_delta': b1/h1 + b2/h2,
        'wrong_double_ridge_weight': (b1+b2)/(h1+h2),
        'correct_pooled_P': 1/(h1+h2-1),
        'wrong_average_P': (1/h1+1/h2)/2,
    }
    assert pooled_w == 1/6

    # Fitting a fresh batch around the latest parent loses old curvature.
    results['repeated_parent_ridge_is_not_rls'] = {
        'batch_weight': 4/3,
        'first_y1_then_y3': (3 + .5)/2,
        'first_y3_then_y1': (1 + 1.5)/2,
        'rows': [[1., 1.], [1., 3.]],
    }

    # SUM versus MEAN objective and equal-user weighting are different.
    results['weighting_semantics'] = {
        'user_a_targets': [0.], 'user_b_targets': [2., 2., 2.],
        'sample_sum_lambda1': 6/5,
        'user_mean_sum_lambda1': 2/3,
        'global_mean_lambda1': 1.5/2,
        'global_mean_lambda_quarter_matches_sum': 1.5/(1+.25),
    }

    # Exponential forgetting by common event time; fixed prior must not decay.
    half_life = 10.
    decay = lambda dt: 2. ** (-dt / half_life)
    t1, t2, now = 0., 10., 10.
    a1, a2 = decay(now-t1), decay(now-t2)
    correct = (a1*1+a2*3)/(1+a1+a2)
    h_old, b_old = 2., 1.
    gamma = decay(now-t1)
    h_fixed = gamma*h_old+(1-gamma)*1+1
    b_fixed = gamma*b_old+(1-gamma)*0+3
    assert abs(correct-b_fixed/h_fixed) < 1e-15
    results['forgetting_clocks_and_prior'] = {
        'event_times': [t1, t2], 'reference_time': now, 'half_life': half_life,
        'common_time_weights': [a1, a2],
        'correct_fixed_prior_weight': correct,
        'correct_recurrence_weight': b_fixed/h_fixed,
        'wrong_unaligned_client_reference_times': (1+3)/(1+1+1),
        'different_objective_decayed_prior_weight': (gamma*b_old+3)/(gamma*h_old+1),
    }

    # Duplicated contribution changes the objective unless intentionally reweighted.
    results['duplicate_event'] = {
        'correct_single_event_weight': .5,
        'duplicate_counted_twice_weight': 2/3,
        'two_independent_identical_events_weight': 2/3,
        'note': 'Payload equality cannot distinguish replay from a new independent event.',
    }

    rng = np.random.default_rng(2301)
    z = rng.normal(size=(31, 4))
    y = rng.normal(size=(31, 2))
    weights = np.linspace(.25, 1.7, len(z))
    prior = rng.normal(size=(2, 4))
    lam = .7*np.eye(4)
    s, t = stats(z, y, weights)
    h, b = lam+s, prior@lam+t
    w = solve(h,b)
    m = np.array([[2., .2, 0, 0], [0, .5, 0, 0], [0, 0, 1.5, .1], [0, 0, 0, 1.]])
    invm = np.linalg.inv(m)
    zn = z@m.T
    sn, tn = stats(zn,y,weights)
    new_lam = m@lam@m.T
    new_prior = prior@invm
    wn = solve(new_lam+sn, new_prior@new_lam+tn)
    pt = invm.T@np.linalg.inv(h)@invm
    wrong_wn = solve(lam+sn, new_prior@lam+tn)
    results['invertible_coordinate_transform'] = {
        'stat_transform_error': max(maxerr(sn,m@s@m.T),maxerr(tn,t@m.T)),
        'coefficient_transform_error': maxerr(wn,w@invm),
        'prediction_error_with_transformed_prior': maxerr(zn@wn.T,z@w.T),
        'inverse_transform_error': maxerr(pt,np.linalg.inv(new_lam+sn)),
        'wrong_unchanged_isotropic_ridge_prediction_error': maxerr(zn@wrong_wn.T,z@w.T),
    }
    assert max(results['invertible_coordinate_transform'][name] for name in (
        'stat_transform_error','coefficient_transform_error',
        'prediction_error_with_transformed_prior','inverse_transform_error')) < 1e-12
    assert results['invertible_coordinate_transform']['wrong_unchanged_isotropic_ridge_prediction_error'] > .01

    # Even a noninvertible known map transports moments, but restricts hypotheses.
    reduction = np.array([[1.,0,0,0],[0,1.,1.,0]])
    sr,tr = stats(z@reduction.T,y,weights)
    results['known_rectangular_transform'] = {
        'max_data_stat_error': max(maxerr(sr,reduction@s@reduction.T),maxerr(tr,t@reduction.T)),
        'preserves_full_hypothesis_class': False,
    }
    assert results['known_rectangular_transform']['max_data_stat_error'] < 1e-12

    # Same old augmented first/second moments cannot determine new ReLU moments.
    xa = np.array([-2.,1.,1.])
    xb = np.array([-1.,-1.,2.])
    za,zb = np.c_[xa,np.ones(3)],np.c_[xb,np.ones(3)]
    sa,ta = stats(za,np.ones((3,1)),np.ones(3))
    sb,tb = stats(zb,np.ones((3,1)),np.ones(3))
    na,nb = np.c_[xa,np.maximum(xa,0),np.ones(3)],np.c_[xb,np.maximum(xb,0),np.ones(3)]
    sna,tna = stats(na,np.ones((3,1)),np.ones(3))
    snb,tnb = stats(nb,np.ones((3,1)),np.ones(3))
    assert np.array_equal(sa,sb) and np.array_equal(ta,tb)
    assert not np.array_equal(sna,snb)
    results['nonlinear_cache_impossibility'] = {
        'dataset_a': xa.tolist(), 'dataset_b': xb.tolist(),
        'same_old_augmented_gram': sa.tolist(), 'same_old_rhs': ta.tolist(),
        'relu_square_mass_a': float(sna[1,1]),
        'relu_square_mass_b': float(snb[1,1]),
        'new_weights_a': solve(np.eye(3)+sna,tna).tolist(),
        'new_weights_b': solve(np.eye(3)+snb,tnb).tolist(),
    }

    # Rounding/output truncation relative to a computed FP64 reference, not a
    # certified exact optimum. Solver/Gram construction errors are separate.
    q = 1 << 24
    zq = np.rint(rng.uniform(-3,3,size=(47,5))*q).astype(np.int64)
    zq = np.c_[zq,np.full(len(zq),q,dtype=np.int64)]
    zf = zq.astype(float)/q
    yq = np.rint(rng.uniform(-2,2,size=(len(zq),3))*q).astype(np.int64)
    yf = yq.astype(float)/q
    sw,tw = stats(zf,yf,np.ones(len(zf)))
    hw = sw+np.eye(zf.shape[1])
    wf = solve(hw,tw)
    # Inputs chosen far from half ties; native Rust rounds ties away from zero.
    wfq = np.where(wf >= 0,np.floor(wf*q+.5),np.ceil(wf*q-.5)).astype(np.int64)
    int_preds = []
    for row in zq:
        vals = []
        for out in wfq:
            acc = sum(int(a)*int(b) for a,b in zip(row,out))
            vals.append((abs(acc)//q)*(-1 if acc<0 else 1))
        int_preds.append(vals)
    actual = np.array(int_preds,dtype=float)/q
    reference = zf@wf.T
    bounds = (np.sum(np.abs(zf),axis=1)*.5+1)/q
    ratio = np.max(np.max(np.abs(actual-reference),axis=1)/bounds)
    err = wfq.astype(float)/q-wf
    objective_excess = float(np.trace(err@hw@err.T))
    objective_bound = float(np.linalg.norm(hw,2)*err.size/(4*q*q))
    assert ratio <= 1+1e-10 and objective_excess <= objective_bound*(1+1e-10)
    results['q24_rounding_bounds'] = {
        'max_prediction_error_from_fp64_reference': maxerr(actual,reference),
        'max_error_to_per_row_bound_ratio': float(ratio),
        'rounding_error_quadratic_form': objective_excess,
        'spectral_rounding_form_bound': objective_bound,
        'scope': ('No clipping/overflow, exact input Q24, rounded FP64 coefficients '
                  'then one truncation. This checks rounding relative to the '
                  'computed reference, not solver error or a certified optimum.'),
    }

    source_root = Path(__file__).resolve().parents[2] / 'codex-rs/hepta-neuron/src'
    sources = ['cell_head_ridge.rs','cell_head_ridge_solver.rs','cell_readout_learner.rs',
               'cell_head_retention.rs','shared_encoder.rs','cell_edge.rs']
    results['source_sha256'] = {
        name: hashlib.sha256((source_root/name).read_bytes()).hexdigest()
        for name in sources if (source_root/name).exists()
    }
    results['numpy_version'] = np.__version__
    results['elapsed_seconds'] = time.perf_counter()-started
    results['scope'] = 'Finite-dimensional identities and counterexamples only; no agent/foundation-model validation.'
    args.output.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(results,indent=2,ensure_ascii=False))


if __name__ == '__main__':
    main()
