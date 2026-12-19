#!/usr/bin/env python3
"""Small reproducible inverse-endpoint experiments; no pretrained LLM is used.

Run: OPENBLAS_NUM_THREADS=1 python endpoint_inverse.py --seeds 20

All labels in the analytical-cell experiment are generated independently of the
chosen cell basis. The sufficient-statistics result concerns a frozen feature
map and a quadratic readout objective, not identification of nonlinear weights.
"""
import argparse
import hashlib
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import scipy
from scipy.special import log_ndtr, ndtr


def mse(a, b):
    return float(np.mean(np.square(np.asarray(a) - np.asarray(b))))


def rms(a):
    return float(np.sqrt(np.mean(np.square(a))))


def nullspace(a, rtol=1e-11):
    _, s, vt = np.linalg.svd(a, full_matrices=True)
    tol = rtol * s[0] if len(s) and s[0] else rtol
    rank = int(np.sum(s > tol))
    return vt[rank:].T, rank


def ridge_stats(phi, y, lam):
    n, p = phi.shape
    g = phi.T @ phi
    b = phi.T @ y
    return np.linalg.solve(g + n * lam * np.eye(p), b)


def ridge_augmented_svd(phi, y, lam):
    n, p = phi.shape
    a = np.vstack([phi, np.sqrt(n * lam) * np.eye(p)])
    b = np.concatenate([y, np.zeros(p)])
    return np.linalg.lstsq(a, b, rcond=None)[0]


def objective(phi, y, w, lam):
    return float(np.mean((phi @ w - y) ** 2) + lam * (w @ w))


def first_passage(a, mu, sigma, horizon):
    """P(inf{t: mu*t+sigma*B_t >= a} <= horizon), a>0.

    The second summand uses log_ndtr to avoid exp(large)*Phi(negative).
    """
    v = sigma * np.sqrt(horizon)
    z1 = (mu * horizon - a) / v
    z2 = (-mu * horizon - a) / v
    log_second = 2 * mu * a / sigma**2 + log_ndtr(z2)
    return np.clip(ndtr(z1) + np.exp(np.minimum(log_second, 0)), 0, 1)


def discounted_hit(a, mu, sigma, discount):
    """E[exp(-discount*tau) 1{tau<infinity}], an infinite-horizon value."""
    return np.exp(a * (mu - np.sqrt(mu**2 + 2 * discount * sigma**2)) / sigma**2)


def analytical_features(x):
    """30 fixed features; these are Hepta-inspired, not repository Hepta cells.

    The up/down first-passage risks and discounted-hit values share the same
    Brownian generator for each direction. No event/reset dynamics are claimed.
    """
    s, c = x[:, 0], x[:, 1]
    cols = [np.ones(len(x)), s / 3, c / 2, (s / 3)**2,
            (c / 2)**2, s * c / 6]
    pars = [
        (0.5, 0.6, 0.4, 0.05, 0.8, 0.5, -0.1),
        (0.8, 0.8, 0.8, 0.10, -0.7, 0.9, 0.2),
        (1.2, 1.0, 1.0, 0.15, 1.2, -0.4, 0.0),
        (1.7, 1.2, 1.5, 0.25, 0.4, 1.1, -0.3),
        (2.3, 0.7, 2.0, 0.40, -1.1, 0.3, 0.4),
        (3.0, 0.9, 2.5, 0.60, 0.9, -0.8, 0.1),
    ]
    for a, sig, t, discount, alpha, beta, offset in pars:
        mu = alpha * s + beta * c + offset
        cols.extend([first_passage(a, mu, sig, t),
                     first_passage(a, -mu, sig, t),
                     discounted_hit(a, mu, sig, discount),
                     discounted_hit(a, -mu, sig, discount)])
    return np.column_stack(cols)


def independent_target(x):
    """Not generated from analytical_features or a hidden readout weight."""
    s, c = x[:, 0], x[:, 1]
    return (np.sin(1.2 * s) + 0.45 * c**2 - 0.3 * s * c
            + 0.16 * np.maximum(s + 0.5 * c, 0)**2
            + 0.18 * np.cos(1.7 * c))


def generic_features(x, kind):
    """Same 30-dimensional, label-independent controls; no hyperparameter search.

    The first six columns are shared with the analytical basis. Frequencies,
    slopes, and offsets are frozen once, independently of training/test labels.
    """
    rng = np.random.default_rng(51809)
    s, c = x[:, 0], x[:, 1]
    base = np.column_stack([np.ones(len(x)), s/3, c/2, (s/3)**2,
                            (c/2)**2, s*c/6])
    if kind == "tanh":
        slopes = rng.normal(size=(2,24)) * 0.8
        offsets = rng.uniform(-2,2,24)
        return np.column_stack([base, np.tanh(x@slopes+offsets)])
    if kind == "fourier":
        freqs = rng.normal(size=(2,12)) * 0.8
        phase = x@freqs
        return np.column_stack([base, np.sin(phase), np.cos(phase)])
    raise ValueError(kind)


def draw_client(rng, n, center):
    s = rng.normal(center, 0.55, n)
    c = 0.25 * s + rng.normal(0, 0.8, n)
    return np.column_stack([s, c])


def experiment_a(seed):
    rng = np.random.default_rng(seed)
    d, n, q = 32, 12, 4
    x = rng.normal(size=(n, d))
    w_true = rng.normal(size=(d, q)) / np.sqrt(d)
    y = x @ w_true
    w_min = np.linalg.lstsq(x, y, rcond=None)[0]
    basis, rank = nullspace(x)
    perturb = basis @ (rng.normal(size=(basis.shape[1], q)) / np.sqrt(d))
    xt = rng.normal(size=(5000, d))
    variants = []
    for scale in (0.0, 1.0, 3.0):
        w = w_min + scale * perturb
        variants.append({"nullspace_scale": scale,
                         "observed_endpoint_mse": mse(x @ w, y),
                         "unobserved_input_mse": mse(xt @ w, xt @ w_true),
                         "weight_rmse_from_teacher": rms(w-w_true),
                         "weight_frobenius_norm": float(np.linalg.norm(w))})
    x_rich = np.vstack([x, rng.normal(size=(96-n, d))])
    w_rich = np.linalg.lstsq(x_rich, x_rich @ w_true, rcond=None)[0]
    # Even observing the complete linear input-output map does not identify a
    # two-layer factorization: A Q and Q^{-1} B have identical products.
    a = rng.normal(size=(12, 20))
    b = rng.normal(size=(20, 6))
    diag = np.geomspace(0.3, 3.0, 20)
    a2, b2 = a * diag, b / diag[:, None]
    return {"seed": seed, "input_dimension": d, "output_dimension": q,
            "observed_samples": n, "observed_input_rank": rank,
            "nullspace_dimension_per_output": int(basis.shape[1]),
            "variants": variants,
            "rich_input_rank": int(np.linalg.matrix_rank(x_rich)),
            "rich_input_count": len(x_rich),
            "rich_unobserved_input_mse": mse(xt @ w_rich, xt @ w_true),
            "rich_weight_rmse": rms(w_rich-w_true),
            "gauge_product_max_absolute_difference": float(np.max(np.abs(a@b-a2@b2))),
            "gauge_factor_rmse_a": rms(a-a2), "gauge_factor_rmse_b": rms(b-b2)}


def experiment_b_d(seed):
    rng = np.random.default_rng(10000 + seed)
    counts, centers = [40, 80, 160, 320], [-2.5, -1.0, 1.0, 2.5]
    lam, noise = 1e-3, 0.15
    xs = [draw_client(rng, n, c) for n, c in zip(counts, centers)]
    ys = [independent_target(x) + rng.normal(0, noise, len(x)) for x in xs]
    feature_start = time.perf_counter()
    phis = [analytical_features(x) for x in xs]
    feature_seconds = time.perf_counter() - feature_start
    phi, y = np.vstack(phis), np.concatenate(ys)
    n, p = phi.shape

    stats_start = time.perf_counter()
    g, b = phi.T @ phi, phi.T @ y
    stats_seconds = time.perf_counter() - stats_start
    a = g/n + lam*np.eye(p)
    bb = b/n
    direct_times = []
    for _ in range(11):
        ts = time.perf_counter()
        w = np.linalg.solve(a, bb)
        direct_times.append(time.perf_counter()-ts)
    local_stats = [(pp.T @ pp, pp.T @ yy, len(pp)) for pp, yy in zip(phis, ys)]
    gs = sum(item[0] for item in local_stats)
    bs = sum(item[1] for item in local_stats)
    ns = sum(item[2] for item in local_stats)
    w_sum = np.linalg.solve(gs + ns*lam*np.eye(p), bs)
    local_ws = [ridge_stats(pp, yy, lam) for pp, yy in zip(phis, ys)]
    w_avg = sum(k * ww for k, ww in zip(counts, local_ws))/n
    w_svd = ridge_augmented_svd(phi, y, lam)

    # The mixture test distribution follows the same sample weights as train.
    test_x = np.vstack([draw_client(rng, k*10, c) for k,c in zip(counts,centers)])
    test_phi = analytical_features(test_x)
    test_y = independent_target(test_x)
    # All clients withheld this central input region in their center selection;
    # density overlap remains because Gaussian distributions have full support.
    transfer_x = draw_client(rng, 4000, 0.0)
    transfer_phi = analytical_features(transfer_x)
    transfer_y = independent_target(transfer_x)
    loo_phi, loo_y = np.vstack(phis[:2]+phis[3:]), np.concatenate(ys[:2]+ys[3:])
    w_loo = ridge_stats(loo_phi, loo_y, lam)
    loo_x = draw_client(rng, 3000, centers[2])
    loo_test_phi, loo_test_y = analytical_features(loo_x), independent_target(loo_x)
    base_poly = 6
    w_poly = ridge_stats(phi[:, :base_poly], y, lam)
    generic = {}
    all_x = np.vstack(xs)
    for kind in ("tanh", "fourier"):
        gen_phi = generic_features(all_x, kind)
        gen_test_phi = generic_features(test_x, kind)
        gen_transfer_phi = generic_features(transfer_x, kind)
        gen_w = ridge_stats(gen_phi,y,lam)
        generic[kind] = {"feature_dimension": int(gen_phi.shape[1]),
                         "mixture_test_mse": mse(gen_test_phi@gen_w,test_y),
                         "new_center_test_mse": mse(gen_transfer_phi@gen_w,transfer_y)}
    b_result = {
        "seed": seed, "client_counts": counts, "client_centers": centers,
        "feature_dimension": p, "noise_standard_deviation": noise,
        "ridge_lambda_for_mean_square_objective": lam,
        "data_feature_rank": int(np.linalg.matrix_rank(phi)),
        "regularized_matrix_condition": float(np.linalg.cond(a)),
        "aggregate_vs_central_max_weight_difference": float(np.max(np.abs(w-w_sum))),
        "svd_vs_normal_max_weight_difference": float(np.max(np.abs(w-w_svd))),
        "aggregate_vs_central_max_prediction_difference": float(np.max(np.abs(test_phi@(w-w_sum)))),
        "gram_aggregation_relative_error": float(np.linalg.norm(g-gs)/np.linalg.norm(g)),
        "objective_central": objective(phi,y,w,lam),
        "objective_aggregate": objective(phi,y,w_sum,lam),
        "objective_local_parameter_average": objective(phi,y,w_avg,lam),
        "mixture_test_mse_central": mse(test_phi@w,test_y),
        "mixture_test_mse_aggregate": mse(test_phi@w_sum,test_y),
        "mixture_test_mse_local_parameter_average": mse(test_phi@w_avg,test_y),
        "mixture_test_mse_polynomial_6_features": mse(test_phi[:,:base_poly]@w_poly,test_y),
        "new_center_test_mse_central": mse(transfer_phi@w,transfer_y),
        "new_center_test_mse_local_parameter_average": mse(transfer_phi@w_avg,transfer_y),
        "leftout_client_test_mse_without_client": mse(loo_test_phi@w_loo,loo_test_y),
        "leftout_client_test_mse_with_client": mse(loo_test_phi@w,loo_test_y),
        "same_dimension_generic_controls": generic,
        "per_client_upload_scalar_count": p*p+p+1,
        "per_client_upload_scalar_count_with_symmetric_packing": p*(p+1)//2+p+1,
        "privacy_or_byzantine_protection_implemented": False,
    }

    # Baseline gets precisely the same precomputed statistics. This favors GD
    # over full-batch sample passes and isolates the optimizer comparison.
    evals = np.linalg.eigvalsh(a)
    stepsize = 1/evals[-1]
    w_gd = np.zeros(p)
    opt_obj = objective(phi,y,w,lam)
    checkpoints = []
    timing0 = time.perf_counter()
    steps_to_record = {1, 10, 100, 1000, 10000, 20000}
    for k in range(1,20001):
        w_gd -= stepsize*(a@w_gd-bb)
        if k in steps_to_record:
            elapsed = time.perf_counter()-timing0
            # Evaluate objective through the same quadratic independently of
            # sample predictions; exclude evaluation from subsequent timing.
            ts = time.perf_counter()
            gap = float((w_gd-w) @ a @ (w_gd-w))
            checkpoints.append({"iterations":k,"optimizer_seconds":elapsed,
                                "objective_gap":gap,
                                "mixture_test_mse":mse(test_phi@w_gd,test_y),
                                "max_weight_difference_from_direct":float(np.max(np.abs(w_gd-w)))})
            timing0 += time.perf_counter()-ts
    # Equal wall-clock optimizer budget, repeated enough to resolve microseconds.
    gd_step_start = time.perf_counter()
    temp = np.zeros(p)
    for _ in range(10000):
        temp -= stepsize*(a@temp-bb)
    step_seconds = (time.perf_counter()-gd_step_start)/10000
    direct_median = float(np.median(direct_times))
    equal_budget_steps = max(0, int(direct_median/step_seconds))
    equal_budget_w = np.zeros(p)
    for _ in range(equal_budget_steps):
        equal_budget_w -= stepsize*(a@equal_budget_w-bb)
    d_result = {
        "seed":seed,"objective_definition":"mean((Phi w-y)^2)+lambda*||w||^2",
        "gradient_algorithm":"GD on shared sufficient statistics, step=1/lambda_max(G/n+lambda I)",
        "gradient_eigensolver_time_included":False,
        "feature_seconds_shared":feature_seconds,
        "statistic_formation_seconds_shared":stats_seconds,
        "direct_solve_optimizer_seconds_median_11":direct_median,
        "gd_optimizer_seconds_per_step_mean_10000":step_seconds,
        "direct_pipeline_seconds":feature_seconds+stats_seconds+direct_median,
        "direct_objective":opt_obj,
        "gd_checkpoints":checkpoints,
        "estimated_equal_optimizer_time_gd_steps":equal_budget_steps,
        "equal_time_gd_objective_gap":float((equal_budget_w-w)@a@(equal_budget_w-w)),
        "timing_limitation":"CPU microbenchmarks only; no GPU, network, full LLM, or production speed claim. GD step-size eigendecomposition excluded, favoring GD."
    }
    return b_result,d_result


def experiment_c(seed):
    rng=np.random.default_rng(20000+seed)
    d, old_dim, n_new = 32,8,48
    w0=rng.normal(size=d)/np.sqrt(d)
    truth=np.concatenate([np.zeros(old_dim), rng.normal(size=d-old_dim)/np.sqrt(d-old_dim)])
    old_anchor=np.column_stack([rng.normal(size=(24,old_dim)),np.zeros((24,d-old_dim))])
    n_basis, old_rank=nullspace(old_anchor)
    new_x=rng.normal(size=(n_new,d))
    clean_y=new_x@(w0+truth)
    observed_y=clean_y+rng.normal(0,.2,n_new)
    resid=observed_y-new_x@w0
    lam=1e-3
    unconst=ridge_stats(new_x,resid,lam)
    z=ridge_stats(new_x@n_basis,resid,lam)
    constrained=n_basis@z
    old_test=np.column_stack([rng.normal(size=(5000,old_dim)),np.zeros((5000,d-old_dim))])
    new_test=rng.normal(size=(5000,d))
    # Independent broad old domain: protecting 8 endpoint directions fails to
    # protect all possible old inputs. This is a separate safety counterexample.
    broad_old_test=rng.normal(size=(5000,d))
    full_anchors=rng.normal(size=(64,d))
    full_n, full_rank=nullspace(full_anchors)
    return {
        "seed":seed,"dimension":d,"new_samples":n_new,
        "old_support_dimension":old_dim,"old_anchor_rank":old_rank,
        "feasible_edit_dimension":int(n_basis.shape[1]),
        "noise_standard_deviation":.2,
        "old_supported_domain_mse_baseline":0.,
        "old_supported_domain_mse_unconstrained":mse(old_test@unconst,0.),
        "old_supported_domain_mse_constrained":mse(old_test@constrained,0.),
        "new_domain_mse_baseline":mse(new_test@truth,0.),
        "new_domain_mse_unconstrained":mse(new_test@unconst,new_test@truth),
        "new_domain_mse_constrained":mse(new_test@constrained,new_test@truth),
        "protected_anchor_max_absolute_change":float(np.max(np.abs(old_anchor@constrained))),
        "broad_old_domain_change_mse_despite_anchor_preservation":mse(broad_old_test@constrained,0.),
        "full_support_anchor_rank":full_rank,
        "full_support_exact_preservation_feasible_edit_dimension":int(full_n.shape[1]),
        "interpretation":"Compatible old subspace permits exact retention and new learning. Sparse anchors do not preserve a broader domain; full-rank exact preservation removes all linear edit freedom."
    }


def formula_checks():
    a=np.array([.2,.5,1.,2.,4.]);sig=np.array([.4,.8,1.,1.5,.6]);t=np.array([.2,.8,1.,2.,3.])
    zero_mu=first_passage(a,np.zeros(5),sig,t)
    reflection=2*ndtr(-a/(sig*np.sqrt(t)))
    rate=.3
    lap=discounted_hit(a,0,sig,rate)
    lap_expected=np.exp(-a*np.sqrt(2*rate)/sig)
    checks={"zero_drift_reflection_max_absolute_error":float(np.max(np.abs(zero_mu-reflection))),
            "zero_drift_laplace_max_absolute_error":float(np.max(np.abs(lap-lap_expected)))}
    assert checks["zero_drift_reflection_max_absolute_error"]<1e-13
    assert checks["zero_drift_laplace_max_absolute_error"]<1e-13
    return checks


def summarize(values):
    v=np.asarray(values,dtype=float)
    return {"mean":float(v.mean()),"std_across_seeds":float(v.std(ddof=1)) if len(v)>1 else 0.,
            "min":float(v.min()),"max":float(v.max()),"median":float(np.median(v))}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--seeds",type=int,default=20)
    parser.add_argument("--output",type=Path,default=Path(__file__).with_name("endpoint_results.json"))
    args=parser.parse_args()
    assert args.seeds>=2
    started=datetime.now(timezone.utc).isoformat()
    start=time.perf_counter(); cpu_start=time.process_time()
    aa=[];bb=[];cc=[];dd=[]
    checks=formula_checks()
    for seed in range(args.seeds):
        aa.append(experiment_a(seed))
        b,d=experiment_b_d(seed);bb.append(b);dd.append(d)
        cc.append(experiment_c(seed))
    summary={
        "a_min_norm_unseen_mse":summarize([a["variants"][0]["unobserved_input_mse"] for a in aa]),
        "a_scale_1_unseen_mse":summarize([a["variants"][1]["unobserved_input_mse"] for a in aa]),
        "a_scale_3_unseen_mse":summarize([a["variants"][2]["unobserved_input_mse"] for a in aa]),
        "a_max_observed_endpoint_mse":max(v["observed_endpoint_mse"] for a in aa for v in a["variants"]),
        "a_rich_unseen_mse":summarize([a["rich_unobserved_input_mse"] for a in aa]),
        "b_aggregate_central_max_weight_difference":max(b["aggregate_vs_central_max_weight_difference"] for b in bb),
        "b_aggregate_central_max_prediction_difference":max(b["aggregate_vs_central_max_prediction_difference"] for b in bb),
        "b_svd_normal_max_weight_difference":max(b["svd_vs_normal_max_weight_difference"] for b in bb),
    }
    for key in ("mixture_test_mse_central","mixture_test_mse_local_parameter_average",
                "mixture_test_mse_polynomial_6_features","new_center_test_mse_central",
                "new_center_test_mse_local_parameter_average","leftout_client_test_mse_without_client",
                "leftout_client_test_mse_with_client","regularized_matrix_condition"):
        summary["b_"+key]=summarize([b[key] for b in bb])
    for key in ("old_supported_domain_mse_unconstrained","old_supported_domain_mse_constrained",
                "new_domain_mse_baseline","new_domain_mse_unconstrained","new_domain_mse_constrained",
                "broad_old_domain_change_mse_despite_anchor_preservation"):
        summary["c_"+key]=summarize([c[key] for c in cc])
    for kind in ("tanh", "fourier"):
        for domain in ("mixture", "new_center"):
            summary[f"b_{kind}_30_features_{domain}_test_mse"] = summarize([
                b["same_dimension_generic_controls"][kind][f"{domain}_test_mse"] for b in bb])
    for key in ("direct_pipeline_seconds","direct_solve_optimizer_seconds_median_11",
                "estimated_equal_optimizer_time_gd_steps","equal_time_gd_objective_gap"):
        summary["d_"+key]=summarize([d[key] for d in dd])
    summary["d_gd_checkpoints"]=[{"iterations":dd[0]["gd_checkpoints"][i]["iterations"],
                                  "objective_gap":summarize([d["gd_checkpoints"][i]["objective_gap"] for d in dd]),
                                  "optimizer_seconds":summarize([d["gd_checkpoints"][i]["optimizer_seconds"] for d in dd]),
                                  "test_mse":summarize([d["gd_checkpoints"][i]["mixture_test_mse"] for d in dd])}
                                 for i in range(len(dd[0]["gd_checkpoints"]))]
    assert summary["a_max_observed_endpoint_mse"]<1e-20
    assert summary["b_aggregate_central_max_prediction_difference"]<1e-9
    assert summary["b_svd_normal_max_weight_difference"]<1e-9
    result={
        "scope":"Synthetic CPU diagnostics, frozen analytical features and linear readout only; not Hepta production code, LLM checkpoint editing, FBSDE identification, or deployed decentralized training.",
        "metadata":{"started_utc":started,"ended_utc":datetime.now(timezone.utc).isoformat(),
                    "wall_seconds":time.perf_counter()-start,"cpu_seconds":time.process_time()-cpu_start,
                    "python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,
                    "platform":platform.platform(),"seeds":args.seeds,
                    "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    "thread_env":{k:os.environ.get(k) for k in ["OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"]}},
        "analytic_formula_checks":checks,"summary":summary,
        "A_endpoint_identifiability":aa,"B_decentralized_fixed_feature_readout":bb,
        "C_retention_constraints":cc,"D_gradient_comparison":dd,
        "non_claims":["No experiment recovers nonlinear LLM weights from boundary labels.",
                      "No free-form FBSDE coefficient field is identified.",
                      "No claim that Hepta analytical features outperform a matched neural baseline.",
                      "No privacy, Byzantine robustness, consensus, or cross-version feature alignment is implemented.",
                      "CPU optimizer microbenchmarks do not establish end-to-end distributed speedups.",
                      "All seeds are synthetic data replicates; they are not real user trials."]}
    args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"output":str(args.output),"metadata":result["metadata"],"summary":summary},indent=2))


if __name__=="__main__":
    main()
