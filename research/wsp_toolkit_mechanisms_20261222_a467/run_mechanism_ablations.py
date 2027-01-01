"""Frozen public synthetic WSP mechanisms; no Hepta checkpoint quality claim."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
import time

import numpy as np
from scipy.special import erf, expit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "upstream/src"))
from wsp_toolkit.linear_patch import nullspace_linear_patch
from wsp_toolkit.rank1_steer import residual_rank1_edit

SEEDS = [11, 29, 47, 83]


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def orthogonal(rng, n):
    return np.linalg.qr(rng.normal(size=(n, n)))[0]


def mse(a, b):
    return float(np.mean((a-b)**2))


def norm(a):
    return float(np.linalg.norm(a))


def hard_patch(keys, delta, background):
    _u, s, vt = np.linalg.svd(background, full_matrices=True)
    rank = int(np.count_nonzero(s > 1e-10 * max(s[0], 1.0)))
    basis = vt[rank:].T
    projected = keys @ basis
    patch = (basis @ np.linalg.pinv(projected, rcond=1e-12) @ delta).T
    residual = norm(keys @ patch.T-delta)/max(norm(delta), 1e-15)
    return patch, {"background_rank": rank, "nullity": basis.shape[1],
                   "edit_relative_residual": residual, "feasible": residual < 1e-10}


def gradient_patch(keys, delta, background, penalty, steps, projector=None):
    hessian = keys.T @ keys / len(keys) + penalty * background.T @ background / len(background)
    rhs = delta.T @ keys / len(keys)
    if projector is not None:
        hessian = projector @ hessian @ projector
        rhs = rhs @ projector
    step = 0.9 / max(float(np.linalg.norm(hessian, 2)), 1e-12)
    weight = np.zeros_like(rhs)
    for _ in range(steps):
        weight -= step * (weight @ hessian-rhs)
        if projector is not None:
            weight = weight @ projector
    return weight, step


def head_suite(seed):
    rng = np.random.default_rng(seed)
    hold = np.random.default_rng(seed+10000)
    d, hidden, output, protected_rank = 24, 16, 3, 8
    basis = orthogonal(rng, d)
    protected, target = basis[:, :protected_rank], basis[:, protected_rank:protected_rank+2]
    bg = rng.normal(size=(32, protected_rank)) @ protected.T
    bg_hold = hold.normal(size=(64, protected_rank)) @ protected.T
    keys = rng.normal(size=(4, protected_rank)) @ protected.T + rng.normal(size=(4, 2)) @ target.T
    target_hold = (hold.normal(size=(64, protected_rank)) @ protected.T
                   + hold.normal(size=(64, 2)) @ target.T
                   + 0.1 * hold.normal(size=(64, d)))
    off_manifold = hold.normal(size=(64, d))
    rows = [1, 4, 9, 13]
    teacher_patch = np.zeros((hidden, d))
    teacher_patch[rows] = 0.12 * rng.normal(size=(4, 2)) @ target.T
    desired = keys @ teacher_patch.T
    base = rng.normal(scale=0.2, size=(hidden, d)).astype(np.float32)
    readout = rng.normal(scale=0.2, size=(output, hidden))
    teacher = (base.astype(np.float64)+teacher_patch).astype(np.float32)
    hard, geometry = hard_patch(keys, desired, bg)
    projector = np.eye(d)-protected @ protected.T
    official = nullspace_linear_patch(keys, desired, bg, max_rank=2)["delta_w"]
    random_patch = np.zeros_like(teacher_patch)
    random_patch[rows] = rng.normal(size=(4, 2)) @ rng.normal(size=(2, d))
    random_patch *= norm(official)/norm(random_patch)
    arms = {"noop": np.zeros_like(teacher_patch), "oracle": teacher_patch,
            "official_default": official,
            "official_geometry_fraction": nullspace_linear_patch(keys, desired, bg,
                null_frac=(d-protected_rank)/d, max_rank=2)["delta_w"],
            "official_covariance": nullspace_linear_patch(keys, desired, bg,
                null_frac=0.0, max_rank=2)["delta_w"],
            "hard_nullspace": hard,
            "unprotected": nullspace_linear_patch(keys, desired, None, max_rank=2)["delta_w"],
            "reverse_official": -official, "random_rank2_same_norm": random_patch}
    costs = {}
    for name, penalty, steps, projection in (
        ("gradient_500_bg1", 1.0, 500, None),
        ("gradient_500_bg10", 10.0, 500, None),
        ("projected_gradient_200", 1.0, 200, projector)):
        started = time.process_time()
        arms[name], lr = gradient_patch(keys, desired, bg, penalty, steps, projection)
        costs[name] = {"steps": steps, "step_size": lr,
                       "cpu_seconds": time.process_time()-started,
                       "objective": "same intermediate-preactivation targets and background"}

    def forward(x, w, family):
        z = x @ w.astype(np.float64).T
        if family == "gelu_four_rows_rank2":
            z = 0.5*z*(1+erf(z/np.sqrt(2)))
        return z @ readout.T

    records = []
    for family in ("linear_readout_mechanism", "gelu_four_rows_rank2"):
        base_out = forward(target_hold, base, family)
        teacher_out = forward(target_hold, teacher, family)
        baseline_mse = mse(base_out, teacher_out)
        protected_base = forward(bg_hold, base, family)
        tolerance = 32*np.finfo(np.float32).eps*max(1, float(np.max(np.abs(protected_base))))
        for name, patch in arms.items():
            changed = (base.astype(np.float64)+patch).astype(np.float32)
            effect = changed.astype(np.float64)-base.astype(np.float64)
            train_error = mse(forward(keys, changed, family), forward(keys, teacher, family))
            holdout_error = mse(forward(target_hold, changed, family), teacher_out)
            protected_out = forward(bg_hold, changed, family)
            drift = float(np.max(np.abs(protected_out-protected_base)))
            records.append({"seed": seed, "family": family, "arm": name,
                "train_output_mse": train_error, "target_holdout_mse": holdout_error,
                "target_holdout_gain_fraction": 1-holdout_error/baseline_mse,
                "protected_holdout_mse": mse(protected_out, protected_base),
                "protected_max_abs_drift": drift, "protected_tolerance": float(tolerance),
                "protected_gate_pass": bool(drift <= tolerance),
                "off_manifold_mse_to_teacher": mse(forward(off_manifold, changed, family),
                                                     forward(off_manifold, teacher, family)),
                "effective_changed_rows": int(np.count_nonzero(np.linalg.norm(effect, axis=1)>1e-12)),
                "effective_patch_numerical_rank_rtol_1e6": int(np.linalg.matrix_rank(effect,
                    tol=max(norm(effect), 1e-15)*1e-6)),
                "delta_frobenius": norm(effect)})
    # Full-rank background: strict preservation mathematically admits only zero.
    full_bg = rng.normal(size=(64, d)) @ (basis*np.geomspace(1, 0.02, d)).T
    hard_full, full_geometry = hard_patch(keys, desired, full_bg)
    soft_full = nullspace_linear_patch(keys, desired, full_bg, max_rank=2)["delta_w"]
    smallest = float(np.linalg.eigvalsh(full_bg.T @ full_bg)[0])
    leakage = norm(full_bg @ soft_full.T)**2
    lower_bound = smallest * norm(soft_full)**2
    full_geometry.update({"hard_patch_norm": norm(hard_full),
        "official_patch_norm": norm(soft_full), "official_background_squared_drift": leakage,
        "positive_definite_lower_bound": lower_bound,
        "official_edit_relative_error": norm(keys @ soft_full.T-desired)/norm(desired)})
    assert full_geometry["background_rank"] == d and full_geometry["nullity"] == 0
    assert full_geometry["feasible"] is False and leakage >= lower_bound*(1-1e-8)
    return records, {"seed": seed, "geometry": geometry, "full_rank_counterexample": full_geometry,
                     "gradient_costs": costs}


def swiglu_suite(seed):
    rng = np.random.default_rng(seed+20000)
    hold = np.random.default_rng(seed+30000)
    d, hidden = 32, 64
    gate, up = (rng.normal(scale=0.2, size=(hidden, d)) for _ in range(2))
    down = rng.normal(scale=0.2, size=(d, hidden))
    shift = rng.normal(size=d)
    shift /= np.linalg.norm(shift)
    common = np.ones(d)*0.4
    pos = common+3*shift+rng.normal(scale=0.3, size=(12, d))
    neg = common+rng.normal(scale=0.5, size=(16, d))
    bg = rng.normal(scale=0.8, size=(24, d))
    pos_hold = common+3*shift+hold.normal(scale=0.3, size=(64, d))
    neg_hold = common+hold.normal(scale=0.5, size=(64, d))
    bg_hold = hold.normal(scale=0.8, size=(64, d))
    direction = rng.normal(size=d)
    direction /= np.linalg.norm(direction)
    target = 0.45*direction
    keyword = dict(w_gate=gate, w_up=up, w_down=down, target_dir=direction,
                   alpha=0.9, target_norm=0.5)
    default = residual_rank1_edit(pos, neg, bg, **keyword)
    no_strength = residual_rank1_edit(pos, neg, bg, bg_protect_strength=0.0, **keyword)
    no_background = residual_rank1_edit(pos, neg, np.zeros((1, d)),
                                       bg_protect_strength=0.0, **keyword)
    random_patch = np.outer(rng.normal(size=hidden), rng.normal(size=d))
    random_patch *= norm(default["delta_w"])/norm(random_patch)
    arms = {"noop": np.zeros_like(up), "official_protected": default["delta_w"],
            "background_strength_zero": no_strength["delta_w"],
            "background_removed": no_background["delta_w"],
            "reverse": -default["delta_w"], "random_rank1_same_norm": random_patch}

    def effect(x, patch):
        # For an up-projection edit the fixed SwiGLU gate makes this exact.
        z = x @ gate.T
        return ((z*expit(z))*(x @ patch.T)) @ down.T

    rows = []
    for name, patch in arms.items():
        wanted = np.broadcast_to(target, (len(pos_hold), d))
        true_effect = effect(pos_hold, patch)
        bg_effect = effect(bg_hold, patch)
        rows.append({"seed": seed, "family": "actual_swiglu_up_effect", "arm": name,
            "target_holdout_mse": mse(true_effect, wanted),
            "target_holdout_gain_fraction": 1-mse(true_effect, wanted)/mse(np.zeros_like(wanted), wanted),
            "negative_holdout_drift_rms": float(np.sqrt(np.mean(effect(neg_hold, patch)**2))),
            "protected_background_holdout_drift_rms": float(np.sqrt(np.mean(bg_effect**2))),
            "protected_background_max_abs_drift": float(np.max(np.abs(bg_effect))),
            "delta_frobenius": norm(patch)})
    z = pos @ gate.T
    proxy = 0.72*np.mean(z, axis=0)
    actual_mean = np.mean(z*expit(z), axis=0)
    # The exposed gate-count argument is unused at the pinned source.
    altered_count = residual_rank1_edit(pos, neg, bg, min_pos_gates=1, **keyword)["delta_w"]
    assert np.array_equal(altered_count, default["delta_w"])
    return rows, {"seed": seed, "mean_gate_proxy_relative_error": norm(proxy-actual_mean)/norm(actual_mean),
                  "min_pos_gates_1_vs_default_bit_identical": True,
                  "reported_active_pos_gates": default["diagnostics"]["active_pos_gates"],
                  "actual_mean_positive_gates": int(np.count_nonzero(np.mean(z, axis=0)>0))}


def main():
    source = Path(__file__).read_bytes()
    protocol = {"schema": "hepta.wsp.toolkit-mechanism-ablation.v1", "seeds": SEEDS,
        "source_sha256": sha256(source).hexdigest(), "upstream_commit": "ca2afba7a241038b22952af3921e6131fb4e285f",
        "head_dimensions": {"input": 24, "hidden": 16, "output": 3, "edited_rows": [1,4,9,13],
                            "rank": 2, "protection_rank": 8},
        "head_train_edit": 4, "head_train_protected": 32,
        "head_independent_holdout_each": 64,
        "swiglu_dimensions": {"input": 32, "hidden": 64},
        "swiglu_train_pos_neg_bg": [12,16,24], "swiglu_independent_holdout_each": 64,
        "head_target_information": "oracle intermediate-preactivation deltas shared by all optimizers",
        "scorer1_checkpoint_used": False, "Hepta147_checkpoint_used": False,
        "GPT_localization_evaluated": False, "hyperparameter_selection_on_holdout": False,
        "precision": "F32-applied weights, F64 evaluator; fixed 32eps protection gate",
        "gradient_steps": [500,500,200], "all_negative_controls_retained": True,
        "guard_compliance_claimed": False, "full_paper_reproduction_claimed": False}
    save(ROOT / "MECHANISM_PROTOCOL.json", protocol)
    started, cpu = time.monotonic(), time.process_time()
    rows, geometry, swiglu_diagnostics = [], [], []
    for seed in SEEDS:
        head, info = head_suite(seed)
        swiglu, diag = swiglu_suite(seed)
        rows.extend(head+swiglu)
        geometry.append(info)
        swiglu_diagnostics.append(diag)
    summary = []
    for family, arm in sorted({(r["family"], r["arm"]) for r in rows}):
        part = [r for r in rows if (r["family"], r["arm"]) == (family, arm)]
        numeric = sorted(set.intersection(*[set(r) for r in part])-
                         {"seed", "family", "arm", "protected_gate_pass"})
        entry = {"family": family, "arm": arm, "n_seeds": len(part)}
        for key in numeric:
            values = [r[key] for r in part]
            entry[key+"_mean"] = float(np.mean(values))
            entry[key+"_min"] = float(np.min(values))
            entry[key+"_max"] = float(np.max(values))
        if "protected_gate_pass" in part[0]:
            entry["protected_gate_pass_count"] = int(sum(r["protected_gate_pass"] for r in part))
        summary.append(entry)
    result = {"schema": "hepta.wsp.toolkit-mechanism-results.v1", "rows": rows,
        "summary": summary, "geometry": geometry, "swiglu_diagnostics": swiglu_diagnostics,
        "cpu_seconds": time.process_time()-cpu, "wall_seconds": time.monotonic()-started,
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "numpy": np.__version__, "checkpoint_quality_improvement_claimed": False}
    save(ROOT / "MECHANISM_RESULT.json", result)
    print(json.dumps({"rows": len(rows), "summary_rows": len(summary),
        "cpu_seconds": result["cpu_seconds"], "wall_seconds": result["wall_seconds"],
        "max_rss_kib": result["max_rss_kib"]}, sort_keys=True))


if __name__ == "__main__":
    main()
