"""One bounded, exposed-data SLSQP diagnostic. Importing does not fit anything."""
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np
from scipy.optimize import minimize, nnls
from scipy.special import logsumexp

PANELS = ("teacher", "protection", "calibration", "transfer", "fresh64")


def array_id(value):
    return dict(shape=list(value.shape), dtype=str(value.dtype),
                sha256=hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest())


def original_energy_gradient(null, flat, shape):
    update = null@np.asarray(flat).reshape(shape)
    return .5*float(np.sum(update**2)), (null.T@update).ravel()


def top1(selected, writable, frozen_max, frozen_token):
    values = np.column_stack((selected, frozen_max))
    tokens = np.column_stack((np.broadcast_to(writable, selected.shape), frozen_token))
    return np.where(values == values.max(axis=1)[:, None], tokens, np.iinfo(np.int64).max).min(axis=1)


def panel(parent, name, writable):
    keys = ("hidden", "selected_logits", "frozen_logmass", "log_partition", "label_logits", "labels",
            "frozen_top1_token", "frozen_max_logit")
    s = {key:parent[name+"_"+key].copy() for key in keys}
    s["hidden"] = s["hidden"].astype(float)
    s["selected_logits"] = s["selected_logits"].astype(float)
    mapping = {int(token):j for j, token in enumerate(writable)}
    s["label_columns"] = np.array([mapping.get(int(token), -1) for token in s["labels"]])
    s["old_partition_grouped"] = logsumexp(np.column_stack((s["selected_logits"], s["frozen_logmass"])), axis=1)
    return s


def values_gradient(s, update, reduction="mean_delta"):
    shift = s["hidden"]@update
    current = s["selected_logits"]+shift
    partition = logsumexp(np.column_stack((current, s["frozen_logmass"])), axis=1)
    probabilities = np.exp(current-partition[:, None])
    rows = np.flatnonzero(s["label_columns"] >= 0)
    target_shift = np.zeros(len(current))
    target_shift[rows] = shift[rows, s["label_columns"][rows]]
    derivative = probabilities.copy()
    derivative[rows, s["label_columns"][rows]] -= 1.
    if reduction == "path":
        # Target-relative logsumexp avoids cancellation at the high-probability boundary.
        if len(rows) != len(current):
            raise ValueError("teacher path targets must all be writable")
        target = current[np.arange(len(current)), s["label_columns"]]
        conditional = logsumexp(np.column_stack((current, s["frozen_logmass"]))-target[:, None], axis=1)
        return float(conditional.sum()), s["hidden"].T@derivative
    changes = partition-s["old_partition_grouped"]-target_shift
    return float(changes.mean()), s["hidden"].T@derivative/len(current)


def metrics(s, update, writable):
    shift = s["hidden"]@update
    current = s["selected_logits"]+shift
    partition = logsumexp(np.column_stack((current, s["frozen_logmass"])), axis=1)
    rows = np.flatnonzero(s["label_columns"] >= 0)
    target_shift = np.zeros(len(current))
    target_shift[rows] = shift[rows, s["label_columns"][rows]]
    changes = partition-s["old_partition_grouped"]-target_shift
    p0 = np.exp(s["selected_logits"]-s["old_partition_grouped"][:, None])
    kl = partition-s["old_partition_grouped"]-np.sum(p0*shift, axis=1)
    old_top = top1(s["selected_logits"], writable, s["frozen_max_logit"], s["frozen_top1_token"])
    new_top = top1(current, writable, s["frozen_max_logit"], s["frozen_top1_token"])
    result = dict(rows=len(current), delta_nll=changes.tolist(), mean_delta_nll=float(changes.mean()),
        parent_partition_grouped_vs_archived_max_abs_difference=float(np.max(np.abs(
            s["old_partition_grouped"]-s["log_partition"].astype(float)))),
        mean_absolute_delta_nll=float(np.abs(changes).mean()), max_absolute_delta_nll=float(np.abs(changes).max()),
        forward_kl=kl.tolist(), mean_forward_kl=float(kl.mean()), max_forward_kl=float(kl.max()),
        parent_nll=(s["old_partition_grouped"]-s["label_logits"]).tolist(),
        candidate_nll=(partition-s["label_logits"]-target_shift).tolist(),
        parent_top1=old_top.tolist(), candidate_top1=new_top.tolist(),
        top1_changes=int(np.count_nonzero(old_top != new_top)),
        max_abs_writable_logit_change=float(np.max(np.abs(shift))),
        frozen_true_label_rows=int(np.count_nonzero(s["label_columns"] < 0)))
    return result, current


def measure(parent, panels, update, protocol):
    writable = parent["writable"]
    observed, arrays = {}, {}
    for name, s in panels.items():
        observed[name], arrays[name+"_writable_logits"] = metrics(s, update, writable)
    path_loss, _ = values_gradient(panels["teacher"], update, "path")
    old = np.vstack((panels["calibration"]["hidden"], panels["transfer"]["hidden"]))
    risk = float(np.sum((old@update)**2)/(2*len(old)))
    exposed_mean = float(np.mean(observed["calibration"]["delta_nll"]+observed["transfer"]["delta_nll"]))
    protection = observed["protection"]
    gates = dict(path_probability=path_loss <= -math.log(protocol["original_path_probability"])
            and math.exp(-path_loss) >= protocol["original_path_probability"],
        teacher_greedy_prediction=observed["teacher"]["candidate_top1"] == parent["targets"].tolist(),
        protection_logit=protection["max_abs_writable_logit_change"] <= protocol["original_protection_logit_max"],
        protection_nll=protection["max_absolute_delta_nll"] <= protocol["original_protection_nll_max"],
        protection_top1=protection["top1_changes"] <= protocol["original_protection_top1_changes_max"],
        old_risk=risk <= protocol["original_old_risk_max"],
        exposed96=exposed_mean <= protocol["original_exposed96_mean_delta_nll_max"],
        exposed64=observed["fresh64"]["mean_delta_nll"] <= protocol["original_exposed64_mean_delta_nll_max"])
    return dict(energy=.5*float(np.sum(update**2)), path_loss=path_loss, path_probability=math.exp(-path_loss),
        old_risk=risk, exposed96_mean_delta_nll=exposed_mean, panels=observed,
        original_cached_gates=gates, all_original_cached_gates_passed=bool(all(gates.values()))), arrays


def fit_once(base, output, manifest, protocol, frozen_commit):
    started = time.monotonic()
    output = Path(output)
    def load_input(role):
        path = (base/manifest["inputs"][role]["path"]).resolve()
        with np.load(path, allow_pickle=False) as a:
            return {key:a[key].copy() for key in a.files}
    parent = load_input("parent_statistics")
    initial = load_input("design951")["ideal_update"].astype(float)
    panels = {name:panel(parent, name, parent["writable"]) for name in PANELS}
    if np.count_nonzero(panels["fresh64"]["label_columns"] < 0) != 44:
        raise ValueError("registered 44 frozen true labels differ")
    p = panels["protection"]["hidden"]
    r = np.vstack((panels["calibration"]["hidden"], panels["transfer"]["hidden"]))
    equality = np.vstack((p, r))
    _, singular, right = np.linalg.svd(equality, full_matrices=True)
    cutoff = 64*np.finfo(float).eps*max(equality.shape)*singular[0]
    rank = int(np.count_nonzero(singular > cutoff))
    null = right[rank:].T
    if rank != 112 or null.shape != (128, 16):
        raise ValueError("registered rank112/null16 geometry differs")
    if np.linalg.norm(equality@null) > 1e-9 or np.linalg.norm(null.T@null-np.eye(16)) > 1e-10:
        raise ValueError("original nullspace residual gate rejected")
    shape = (16, 28)
    start = null.T@initial
    alpha = -math.log(protocol["design_path_probability"])
    nll_limit = protocol["design_exposed64_mean_delta_nll_max"]
    counts = dict(evaluations=0, callbacks=0, scipy_minimize_invocations=0, model_calls=0)
    cache, best = {"x":None}, {"x":None, "energy":float("inf")}
    def evaluate(flat):
        if cache["x"] is None or not np.array_equal(cache["x"], flat):
            update = null@np.asarray(flat).reshape(shape)
            loss, gt = values_gradient(panels["teacher"], update, "path")
            delta, gd = values_gradient(panels["fresh64"], update)
            counts["evaluations"] += 1
            energy = .5*float(np.sum(update**2))
            cache.update(x=np.asarray(flat).copy(), loss=loss, delta=delta, energy=energy,
                         gt=(null.T@gt).ravel(), gd=(null.T@gd).ravel())
            if loss <= alpha and delta <= nll_limit and energy < best["energy"]:
                best.update(x=np.asarray(flat).copy(), energy=energy)
        return cache
    def constraints(flat):
        value = evaluate(flat)
        return np.array([alpha-value["loss"], nll_limit-value["delta"]])
    def constraint_jacobian(flat):
        value = evaluate(flat)
        return -np.vstack((value["gt"], value["gd"]))
    def callback(flat):
        value = evaluate(flat)
        counts["callbacks"] += 1
        record = dict(iteration=counts["callbacks"], energy=value["energy"],
            path_loss=value["loss"], mean_delta_nll=value["delta"],
            design_feasible=bool(value["loss"] <= alpha and value["delta"] <= nll_limit),
            wall_seconds=time.monotonic()-started)
        with (output/"TRACE.jsonl").open("a") as stream:
            stream.write(json.dumps(record, allow_nan=False)+"\n")
    evaluate(start.ravel())
    initial_values = dict(path_loss=cache["loss"], mean_delta_nll=cache["delta"],
        projection_change=float(np.linalg.norm(null@start-initial)), energy=cache["energy"])
    optimizer, error = None, None
    try:
        counts["scipy_minimize_invocations"] += 1
        optimizer = minimize(lambda x:original_energy_gradient(null, x, shape)[0], start.ravel(),
            jac=lambda x:original_energy_gradient(null, x, shape)[1],
            method="SLSQP", constraints=[dict(type="ineq", fun=constraints, jac=constraint_jacobian)],
            callback=callback, options=dict(maxiter=protocol["max_iterations"], ftol=protocol["ftol"], disp=False))
        evaluate(optimizer.x)
    except Exception as exc:
        error = type(exc).__name__+": "+str(exc)
    selected = (best["x"] if best["x"] is not None else
                optimizer.x if optimizer is not None and np.isfinite(optimizer.x).all() else cache["x"])
    update = np.ascontiguousarray(null@selected.reshape(shape), dtype=np.float64)
    ideal, ideal_arrays = measure(parent, panels, update, protocol)
    parent_rows = parent["parent_rows"]
    if parent_rows.dtype != np.float32:
        raise ValueError("parent rows must remain exact F32")
    installed_rows = (parent_rows.astype(float)+update.T).astype(np.float32)
    effective = np.ascontiguousarray((installed_rows.astype(float)-parent_rows.astype(float)).T)
    stored, stored_arrays = measure(parent, panels, effective, protocol)
    loss, gt = values_gradient(panels["teacher"], update, "path")
    delta, gd = values_gradient(panels["fresh64"], update)
    reduced = null.T@update
    columns = np.column_stack(((null.T@gt).ravel(), (null.T@gd).ravel()))
    multipliers, _ = nnls(columns, -reduced.ravel(), maxiter=50)
    mu, nu = map(float, multipliers)
    unprojected = update+mu*gt+nu*gd
    xi = np.linalg.lstsq(equality.T, -unprojected, rcond=1e-12)[0]
    linear = mu*gt+nu*gd+equality.T@xi
    residual = update+linear
    lower = mu*(loss-float(np.sum(gt*update))-alpha)+nu*(delta-float(np.sum(gd*update))-nll_limit)-.5*float(np.sum(linear**2))
    original_lower = lower-mu*(-math.log(protocol["original_path_probability"])-alpha)-nu*(protocol["original_exposed64_mean_delta_nll_max"]-nll_limit)
    energy, gap = ideal["energy"], ideal["energy"]-lower
    design_gates = dict(path=loss <= alpha, exposed64=delta <= nll_limit,
        protection=ideal["panels"]["protection"]["max_abs_writable_logit_change"] <= protocol["ideal_null_protection_max"],
        zero_old_risk=ideal["old_risk"] <= protocol["ideal_old_risk_max"])
    design_feasible = bool(all(design_gates.values()))
    negative_allowance = 64*np.finfo(float).eps*sum(update.shape)*max(1., energy)
    optimality = bool(design_feasible and np.linalg.norm(residual) <= protocol["optimality_stationarity_relative_max"]*max(1., np.linalg.norm(update))
        and -negative_allowance <= gap <= protocol["optimality_gap_relative_max"]*max(1., energy))
    admission = bool(error is None and design_feasible and ideal["all_original_cached_gates_passed"] and stored["all_original_cached_gates_passed"])
    arrays = {"direct_nll_update":update, "design951_update":initial,
              "parent_rows":parent_rows, "writable":parent["writable"]}
    np.savez(output/"CANDIDATES.npz", **arrays)
    statistics = {"effective_update":effective, "installed_rows":installed_rows, "null_basis":null,
        "equality_multiplier":xi, "probability_and_nll_multipliers":multipliers}
    for prefix, source in (("ideal", ideal_arrays), ("fp32", stored_arrays)):
        statistics.update({prefix+"_"+name:value for name, value in source.items()})
    for name, s in panels.items():
        for key in ("selected_logits", "frozen_logmass", "label_logits", "labels", "old_partition_grouped", "frozen_max_logit", "frozen_top1_token"):
            statistics[name+"_parent_"+key] = s[key]
    np.savez_compressed(output/"CACHED_STATISTICS.npz", **statistics)
    result = dict(schema="hepta.pft.direct-nll-diagnostic.results.v1", frozen_commit=frozen_commit,
        normalization_arithmetic="F64 logsumexp of writable logits plus the complete frozen logmass bucket; per-panel differences to archived full partitions are reported; scientific gates are unchanged",
        source_manifest=manifest, protocol=protocol, completed=True, error=error, counts=counts,
        geometry=dict(rank=rank, null_shape=list(null.shape), cutoff=cutoff,
            null_residual=float(np.linalg.norm(equality@null)), null_orthogonality=float(np.linalg.norm(null.T@null-np.eye(16))),
            null_basis=array_id(null)), initial=initial_values,
        optimizer=dict(success=bool(optimizer.success) if optimizer is not None else False,
            status=int(optimizer.status) if optimizer is not None else None,
            message=str(optimizer.message) if optimizer is not None else error,
            iterations=int(optimizer.nit) if optimizer is not None else None),
        selected_best_design_feasible=best["x"] is not None, design_gates=design_gates,
        ideal_candidate=ideal, fp32_cache_candidate=stored,
        optimality=dict(accepted=optimality, multipliers=multipliers.tolist(),
            stationarity_norm=float(np.linalg.norm(residual)), equality_residual_norm=float(np.linalg.norm(equality@update)),
            complementarity=[mu*(loss-alpha), nu*(delta-nll_limit)],
            design_zero_risk_energy_lower=lower, design_zero_risk_dual_gap=gap,
            original_thresholds_zero_risk_energy_lower=original_lower,
            negative_gap_roundoff_allowance=negative_allowance, ordinary_F64_diagnostics=True,
            positive_risk_problem_lower_claim=False, fp32_optimality_claim=False),
        candidate_status="optimality_accepted" if optimality else "feasible_not_optimal" if design_feasible else "failed_design_feasibility",
        cache_joint_gate_before_external_completion=admission,
        actual_admission=dict(all_cached_joint_gates_passed=False, update_array=array_id(update),
            parent_statistics_sha256=manifest["inputs"]["parent_statistics"]["sha256"],
            next64_tokenization_or_evaluation_used=False),
        exposed160_refitting_only=True, unseen_quality_claim=False, wall_seconds=time.monotonic()-started)
    with (output/"WORKER_RESULTS.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False); stream.write("\n")
    return result
