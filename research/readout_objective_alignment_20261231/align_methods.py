"""Fixed-feature objective interventions; no neural-body forward or backward."""
import hashlib
import importlib.util
import json
import time
import zipfile
from pathlib import Path

import numpy as np
from scipy.optimize import minimize, minimize_scalar


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_fit(reference, archive, cached, protocol):
    reference = Path(reference)
    source = reference / "run.py"
    assert digest(source.read_bytes()) == protocol["reference_script_sha256"]
    original_bytes = (reference / "PROTOCOL.json").read_bytes()
    assert digest(original_bytes) == protocol["reference_protocol_sha256"]
    spec = importlib.util.spec_from_file_location("historical_readout", source)
    ref = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)
    original = json.loads(original_bytes)
    assert digest(Path(archive).read_bytes()) == protocol["original_archive_sha256"]
    assert digest(Path(cached).read_bytes()) == protocol["cached_batch_npz_sha256"]
    roles = ["initializer", "pinned_initializer", "fit_features", "fit_input"]
    with zipfile.ZipFile(archive) as package:
        blobs = {role: package.read(original["members"][role]) for role in roles}
    for role in roles:
        if role in original["pinned_input_sha256"]:
            assert digest(blobs[role]) == original["pinned_input_sha256"][role]
    assert blobs["initializer"] == blobs["pinned_initializer"]
    x, labels, saved = ref.read_features(
        blobs["fit_features"], ref.fixture_labels(blobs["fit_input"], 5999),
        [(37 * i + 17) % 1000 for i in range(256)])
    prior = np.frombuffer(blobs["initializer"], dtype="<f8")[76:].reshape(9, 10).copy()
    with np.load(cached, allow_pickle=False) as package:
        old = package["weights"].copy()
        assert np.array_equal(prior, package["original_prior"])
    assert np.max(np.abs(x @ prior - saved["logits"])) <= 5e-12
    assert np.isfinite(x).all() and np.isfinite(prior).all()
    return x, labels, prior, old, saved, blobs


def metrics(x, labels, weights, prior):
    scores = x @ weights
    base = x @ prior
    pred, original = scores.argmax(axis=1), base.argmax(axis=1)
    shifted = scores - scores.max(axis=1, keepdims=True)
    probabilities = np.exp(shifted)
    probabilities /= probabilities.sum(axis=1, keepdims=True)
    ce = np.log(np.exp(shifted).sum(axis=1)) - shifted[np.arange(len(x)), labels]
    rivals = scores.copy()
    rivals[np.arange(len(x)), labels] = -np.inf
    margins = scores[np.arange(len(x)), labels] - rivals.max(axis=1)
    good, old_good = pred == labels, original == labels
    confusion = np.zeros((10, 10), dtype=int)
    np.add.at(confusion, (labels, pred), 1)
    return {
        "rows": len(x), "correct": int(good.sum()), "accuracy": float(good.mean()),
        "mean_ce": float(ce.mean()), "onehot_sse": float(np.sum((scores - np.eye(10)[labels]) ** 2)),
        "delta_frobenius": float(np.linalg.norm(weights - prior)),
        "true_margin_min": float(margins.min()), "true_margin_mean": float(margins.mean()),
        "true_margin_quantiles": np.quantile(margins, [0, .1, .5, .9, 1]).tolist(),
        "prior_right_candidate_wrong": int(np.sum(old_good & ~good)),
        "prior_wrong_candidate_right": int(np.sum(~old_good & good)),
        "both_correct": int(np.sum(old_good & good)), "both_wrong": int(np.sum(~old_good & ~good)),
        "confusion": confusion.tolist(), "class_counts": np.bincount(labels, minlength=10).tolist(),
        "score_contrast_norm": float(np.linalg.norm(scores - scores.mean(axis=1, keepdims=True))),
        "score_rowmean_norm": float(np.linalg.norm(scores.mean(axis=1))),
    }, pred, ce, margins


def margin_targets(scores, labels, margin):
    target = scores.copy()
    maximum = {key: 0.0 for key in ["primal", "stationarity", "complementarity", "row_sum_change"]}
    changed = 0
    for i, (original, label) in enumerate(zip(scores, labels, strict=True)):
        other = np.array([k for k in range(10) if k != label])
        ranked = np.sort(original[other])[::-1]
        for active in range(10):
            level = (original[label] + ranked[:active].sum() + active * margin) / (active + 1)
            if active == 9 or ranked[active] <= level - margin:
                break
        target[i, label] = level
        target[i, other] = np.minimum(original[other], level - margin)
        multipliers = original[other] - target[i, other]
        slack = target[i, label] - target[i, other] - margin
        stationarity = np.r_[target[i, label] - original[label] - multipliers.sum(),
                             target[i, other] - original[other] + multipliers]
        maximum["primal"] = max(maximum["primal"], float(np.maximum(-slack, 0).max()))
        maximum["stationarity"] = max(maximum["stationarity"], float(np.abs(stationarity).max()))
        maximum["complementarity"] = max(maximum["complementarity"], float(np.abs(multipliers * slack).max()))
        maximum["row_sum_change"] = max(maximum["row_sum_change"], float(abs((target[i] - original).sum())))
        changed += bool(np.any(target[i] != original))
    assert max(maximum.values()) <= 1e-10 and np.isfinite(target).all()
    return target, {"changed_rows": changed, "projection_kkt_max_abs": maximum}


def protection(x, labels, prior, fraction):
    scores = x @ prior
    indices = np.flatnonzero((scores[:128].argmax(axis=1) == labels[:128]))
    rows, bounds, original_margins = [], [], []
    for i in indices:
        for rival in range(10):
            if rival == labels[i]:
                continue
            row = np.zeros((9, 10))
            row[:, labels[i]], row[:, rival] = x[i], -x[i]
            gap = scores[i, labels[i]] - scores[i, rival]
            rows.append(row.ravel(order="F"))
            bounds.append(-(1 - fraction) * gap)
            original_margins.append(gap)
    return np.array(rows), np.array(bounds), np.array(original_margins), indices


def fit_arm(name, x, labels, prior, cached, protocol):
    fixed = protocol["fixed_constants"]
    y = np.eye(10)[labels]
    scores = x @ prior
    info = {"converged": True, "eligible": True, "calls": {}, "trace": []}
    ridge = fixed["lambda"]
    if name == "prior":
        return prior.copy(), info
    if name == "cached_onehot_ridge":
        return cached.copy(), info
    if name == "temperature_cached_ridge":
        z = x @ cached
        def objective(log_t):
            q = z / np.exp(log_t)
            q -= q.max(axis=1, keepdims=True)
            loss = float(np.sum(np.log(np.exp(q).sum(axis=1)) - q[np.arange(len(x)), labels]))
            info["trace"].append({"log_temperature": float(log_t), "sum_ce": loss})
            return loss
        result = minimize_scalar(objective, bounds=fixed["temperature_log_bounds"], method="bounded",
                                 options={"xatol": fixed["temperature_xatol"], "maxiter": fixed["temperature_maxiter"]})
        temperature = float(np.exp(result.x))
        weights = cached / temperature
        info.update(temperature=temperature, converged=bool(result.success), eligible=bool(result.success),
                    calls={"scalar_ce": int(result.nfev)}, message=str(result.message),
                    training_predictions_unchanged=bool(np.array_equal((x @ weights).argmax(axis=1), z.argmax(axis=1))))
        info["eligible"] &= info["training_predictions_unchanged"]
        return weights, info
    if name == "softmax_ce":
        import autograd.numpy as anp
        from autograd import grad
        from autograd.scipy.special import logsumexp
        counts = {"objective": 0, "reverse_mode_gradient": 0}
        def raw_objective(vector):
            w = anp.reshape(vector, (9, 10), order="F")
            z = anp.dot(x, w)
            return anp.sum(logsumexp(z, axis=1) - z[anp.arange(len(x)), labels]) + .5 * ridge * anp.sum((w - prior) ** 2)
        derivative = grad(raw_objective)
        def objective(vector):
            counts["objective"] += 1
            value = float(raw_objective(vector))
            info["trace"].append({"evaluation": counts["objective"], "objective": value})
            return value
        def gradient(vector):
            counts["reverse_mode_gradient"] += 1
            return np.asarray(derivative(vector))
        initial = prior.ravel(order="F").copy()
        initial_gradient = gradient(initial)
        p = np.exp(scores - scores.max(axis=1, keepdims=True))
        p /= p.sum(axis=1, keepdims=True)
        control = (x.T @ (p - y)).ravel(order="F")
        error = float(np.max(np.abs(initial_gradient - control)) / (1 + np.max(np.abs(control))))
        assert error <= 1e-12
        result = minimize(objective, initial, jac=gradient, method="L-BFGS-B", options={
            "maxiter": fixed["ce_maxiter"], "maxfun": fixed["ce_maxfun"],
            "gtol": fixed["ce_gtol"], "ftol": fixed["ce_ftol"]})
        final_gradient = gradient(result.x)
        scaled = float(np.max(np.abs(final_gradient)) / (1 + np.max(np.abs(initial_gradient))))
        info.update(calls=counts, iterations=int(result.nit), message=str(result.message),
                    converged=bool(result.success), gradient_control_error=error, scaled_gradient_residual=scaled,
                    eligible=bool(result.success and scaled <= fixed["ce_scaled_gradient_tolerance"]))
        return result.x.reshape(9, 10, order="F"), info
    if name == "centered_onehot_control":
        target = y - .1
    elif name == "scale_matched_onehot":
        centered = scores - scores.mean(axis=1, keepdims=True)
        alpha = float(np.linalg.norm(centered) / np.linalg.norm(y - .1))
        info["alpha"] = alpha
        target = scores.mean(axis=1, keepdims=True) + alpha * (y - .1)
    elif name == "onehot_mean_prior":
        target, ridge = y, fixed["mean_loss_lambda_arm"]
    else:
        assert name in ["margin_projected", "margin_projected_protected"]
        target, extra = margin_targets(scores, labels, fixed["target_margin"])
        info.update(extra)
    residual_target = target - scores
    hessian = x.T @ x + ridge * np.eye(9)
    rhs = x.T @ residual_target
    if name != "margin_projected_protected":
        delta = np.linalg.lstsq(np.vstack([x, np.sqrt(ridge) * np.eye(9)]),
                               np.vstack([residual_target, np.zeros((9, 10))]), rcond=None)[0]
        normal = hessian @ delta - rhs
        scaled = float(np.max(np.abs(normal)) / (1 + np.max(np.abs(rhs))))
        info.update(calls={"augmented_lstsq": 1}, normal_scaled_residual=scaled, eligible=scaled <= 1e-10)
    else:
        a, b, old_margins, anchors = protection(x, labels, prior, fixed["protected_margin_fraction"])
        counts = {"objective": 0, "analytic_gradient": 0, "constraint": 0}
        def objective(vector):
            counts["objective"] += 1
            d = vector.reshape(9, 10, order="F")
            value = float(.5 * np.sum((x @ d - residual_target) ** 2) + .5 * ridge * np.sum(d ** 2))
            info["trace"].append({"evaluation": counts["objective"], "objective": value})
            return value
        def gradient(vector):
            counts["analytic_gradient"] += 1
            return (hessian @ vector.reshape(9, 10, order="F") - rhs).ravel(order="F")
        def constraint(vector):
            counts["constraint"] += 1
            return a @ vector - b
        result = minimize(objective, np.zeros(90), jac=gradient, method="SLSQP",
                          constraints={"type": "ineq", "fun": constraint, "jac": lambda vector: a},
                          options={"maxiter": fixed["qp_maxiter"], "ftol": fixed["qp_ftol"]})
        delta = result.x.reshape(9, 10, order="F")
        slack = constraint(result.x)
        dual = np.asarray(result.multipliers)
        stationarity = gradient(result.x) - a.T @ dual
        kkt = {"primal_max_violation": float(np.maximum(-slack, 0).max()),
               "dual_max_violation": float(np.maximum(-dual, 0).max()),
               "stationarity_scaled": float(np.max(np.abs(stationarity)) / (1 + np.max(np.abs(rhs)))),
               "complementarity_scaled": float(np.max(np.abs(dual * slack)) / (1 + abs(result.fun)))}
        returned_margins = old_margins + a @ result.x
        unchanged = bool(np.all((x[anchors] @ (prior + delta)).argmax(axis=1) == labels[anchors]))
        eligible = (result.success and kkt["primal_max_violation"] <= fixed["qp_primal_tolerance"]
                    and max(kkt[k] for k in ["dual_max_violation", "stationarity_scaled", "complementarity_scaled"]) <= fixed["qp_scaled_kkt_tolerance"]
                    and unchanged and returned_margins.min() > fixed["protected_actual_margin_floor"])
        info.update(calls=counts, iterations=int(result.nit), message=str(result.message),
                    converged=bool(result.success), eligible=bool(eligible), kkt=kkt,
                    protected_rows=int(len(anchors)), constraints=len(b), protected_indices=anchors.tolist(),
                    minimum_original_protected_margin=float(old_margins.min()),
                    minimum_required_protected_margin=float(fixed["protected_margin_fraction"] * old_margins.min()),
                    minimum_actual_protected_margin=float(returned_margins.min()), protected_argmax_verified=unchanged)
    weights = prior + delta
    if name == "centered_onehot_control":
        difference = weights - cached
        contrast_error = float(np.max(np.abs(difference - difference.mean(axis=1, keepdims=True))))
        info["class_contrast_control_max_error"] = contrast_error
        info["eligible"] &= contrast_error <= fixed["class_contrast_control_tolerance"]
    info["lambda"] = ridge
    info["fitted_target_sse"] = float(np.sum((x @ weights - target) ** 2))
    return weights, info
