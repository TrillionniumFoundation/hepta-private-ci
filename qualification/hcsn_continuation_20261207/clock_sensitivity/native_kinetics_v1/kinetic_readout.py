"""Fixed full-state head recipe; every real fit and rejected candidate is charged."""
import time

import numpy as np

from kinetic_state_values import bits_equal, digest, records

RIDGE, MESH = 1e-4, 10.0


def empty_head_cost():
    return {k: 0 for k in ("rms_calls", "rms_feature_positions", "rms_target_positions", "fit_attempts",
        "fit_returns", "fit_seconds", "fit_cpu_seconds", "rank_svd_attempts", "rank_svd_returns",
        "rank_svd_seconds", "rank_svd_cpu_seconds", "predict_matmuls", "matrix_multiplies",
        "evaluations", "target_scalar_equations", "evaluation_target_positions", "cache_checks", "cache_hits",
        "array_hash_bytes", "seconds", "cpu_seconds")}


def units(feature, target, capture, cost):
    if feature.shape != (2, 64, 4, 226) or target.shape != (64, 4, 4):
        raise ValueError("fixed paired TRAIN dimensions")
    cost["rms_calls"] += 1
    cost["rms_feature_positions"] += feature.size
    cost["rms_target_positions"] += target.size
    scale = np.maximum(np.sqrt(np.mean(feature ** 2, axis=(0, 1, 2))), 1e-12)
    output = np.maximum(np.sqrt(np.mean(target ** 2, axis=(0, 1))), 1e-12)
    capture.update(rms_scale=scale, rms_units=output)
    if not np.isfinite(scale).all() or not np.isfinite(output).all():
        raise ArithmeticError("finite original TRAIN units required")
    return scale, output


def design(feature, target, scale, output, capture):
    normalized, truth = feature / scale, target / output
    x = normalized.reshape(-1, 226)
    y = np.broadcast_to(truth, (2, *truth.shape)).reshape(-1, 4)
    mesh = (normalized[0] - normalized[1]).reshape(-1, 226)
    a = np.vstack((x / np.sqrt(len(x)), np.sqrt(RIDGE) * np.eye(226), np.sqrt(MESH / len(mesh)) * mesh))
    b = np.vstack((y / np.sqrt(len(y)), np.zeros((226 + len(mesh), 4))))
    capture.update(design_x=x, design_y=y, design_mesh=mesh, design_augmented=a, target_augmented=b)
    return a, b, x


def rank_diagnostic(x, capture, cost):
    began, cpu = time.perf_counter(), time.process_time()
    cost["rank_svd_attempts"] += 1
    try:
        singular = np.linalg.svd(x, compute_uv=False)
        capture["unregularized_singular_values"] = singular
        cost["rank_svd_returns"] += 1
        cutoff = max(x.shape) * np.finfo(np.float64).eps * singular[0]
        rank = int(np.count_nonzero(singular > cutoff))
        return {"shape": list(x.shape), "rank": rank, "cutoff": float(cutoff),
            "singular_values": singular.tolist(), "residual_row_dof": x.shape[0] - rank,
            "condition": None if rank < x.shape[1] else float(singular[0] / singular[-1]),
            "physical_rows": 256, "independent_samples": "NOT_INFERRED_FROM_CORRELATED_ROWS"}
    finally:
        cost["rank_svd_seconds"] += time.perf_counter() - began
        cost["rank_svd_cpu_seconds"] += time.process_time() - cpu


def prepare_head(feature, target, scale, output, cached, capture, cost):
    began, cpu = time.perf_counter(), time.process_time()
    try:
        a, b, x = design(feature, target, scale, output, capture)
        rank = rank_diagnostic(x, capture, cost)
        if cached is None:
            cost["fit_attempts"] += 1
            cost["target_scalar_equations"] += 2048
            started, started_cpu = time.perf_counter(), time.process_time()
            try:
                weight, residual, aug_rank, singular = np.linalg.lstsq(a, b, rcond=None)
                capture.update(fit_weights=weight, fit_residual_return=residual, fit_singular_return=singular)
                cost["fit_returns"] += 1
            finally:
                cost["fit_seconds"] += time.perf_counter() - started
                cost["fit_cpu_seconds"] += time.process_time() - started_cpu
            if aug_rank != 226 or not np.isfinite(weight).all():
                raise ArithmeticError("full-head fit rank/finite return")
            fit = {"new_fit": True, "augmented_rank": int(aug_rank), "augmented_singular_values": singular.tolist(),
                "augmented_condition": float(singular[0] / singular[-1])}
        else:
            cost["cache_checks"] += 1
            if not bits_equal(scale, cached["scale"]) or not bits_equal(output, cached["units"]):
                raise ValueError("old full-head exact TRAIN RMS identity failed; no fallback fit")
            weight = cached["weights"]
            cost["predict_matmuls"] += 1
            predicted = (feature / scale) @ weight * output
            capture["cached_reproduced_prediction"] = predicted
            if not bits_equal(predicted, cached["prediction"]):
                raise ValueError("old full-head exact output reproduction failed; no fallback fit")
            cost["cache_hits"] += 1
            fit = {"new_fit": False, "historical_fit_retained": True, "augmented_rank": 226,
                "historical_spectrum": "OLD_FULL_HEAD_CONDITIONAL_AUDIT and original RESULTS"}
        cost["matrix_multiplies"] += 2
        residual = a @ weight - b
        stationarity = a.T @ residual
        capture.update(head_augmented_residual=residual, head_stationarity=stationarity)
        head = {"weights": weight.copy(), "scale": scale.copy(), "units": output.copy()}
        identity = digest(records(head, cost))
        record = {"head_sha256": identity, "ridge": RIDGE, "mesh": MESH, "fitted_coefficients": 904,
            "target_definition": "existing sealed target_10", "no_intercept": True,
            "rank_diagnostic": rank, "fit": fit, "stationarity_linf": float(abs(stationarity).max())}
        return head, record
    finally:
        cost["seconds"] += time.perf_counter() - began
        cost["cpu_seconds"] += time.process_time() - cpu


def evaluate(feature, target, head, output_scale, capture, cost):
    cost["evaluations"] += 1
    cost["evaluation_target_positions"] += 2048
    cost["predict_matmuls"] += 1
    normalized = (feature / head["scale"]) @ head["weights"]
    prediction = normalized * head["units"]
    residual = normalized - target / head["units"]
    delta = normalized[0] - normalized[1]
    family = ((prediction - target) / output_scale).reshape(2, 64, 4, 2, 2)
    physical = (prediction - target).reshape(2, 64, 4, 2, 2)
    data = float(np.sum(residual * residual) / 512)
    ridge = float(RIDGE * np.sum(head["weights"] ** 2))
    mesh = float(MESH * np.sum(delta * delta) / 256)
    risks = np.mean(family * family, axis=(1, 2, 4))
    raw = np.mean(physical * physical, axis=(1, 2, 4))
    capture.update(prediction=prediction, normalized_prediction=normalized, objective_residual=residual,
        mesh_delta=delta, protected_risk=risks, physical_risk=raw)
    if not np.isfinite([data, ridge, mesh]).all() or not np.isfinite(risks).all():
        raise ArithmeticError("finite actual TRAIN objective and risks required")
    return {"J": data + ridge + mesh, "data": data, "ridge": ridge, "mesh": mesh,
        "risk_view_family": risks.tolist(), "physical_risk_view_family": raw.tolist(),
        "objective_units": "old TRAIN target RMS; sum outputs /512", "risk_units": "original head.output_scale"}


def accept(candidate, old, sham):
    margins = {"J": candidate["J"] - min(old["J"], sham["J"]),
        "mesh": candidate["mesh"] - min(old["mesh"], sham["mesh"])}
    for view in range(2):
        for family in range(2):
            key = f"risk_{view}_{family}"
            margins[key] = candidate["risk_view_family"][view][family] - min(
                old["risk_view_family"][view][family], sham["risk_view_family"][view][family])
    passed = margins["J"] < 0 and all(v <= 0 for k, v in margins.items() if k != "J")
    return {"passed": passed, "margins": margins, "tolerance": 0.0, "adoption": False}
