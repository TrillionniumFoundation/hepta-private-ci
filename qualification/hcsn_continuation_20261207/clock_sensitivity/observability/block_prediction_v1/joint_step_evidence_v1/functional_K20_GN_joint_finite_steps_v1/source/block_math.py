"""Two exact quadratic blocks in a single frozen physical coefficient metric."""
import time

import numpy as np

RIDGE = 1e-4
MESH = 10.0


def capture_arrays(capture, values, cost):
    if capture is None:
        return
    began = time.perf_counter()
    for key, value in values.items():
        capture[key] = np.asarray(value).copy()
        cost["raw_capture_bytes"] += capture[key].nbytes
    cost["raw_capture_seconds"] += time.perf_counter() - began


def geometry(native, target, channel, scale, target_scale, output_scale):
    if native.shape != (2, 64, 4, 226) or target.shape != (64, 4, 4):
        raise ValueError("original_paired_TRAIN_shape")
    if channel.shape != (28,) or scale.shape != (226,) or target_scale.shape != (4,) or output_scale.shape != (4,):
        raise ValueError("original_frozen_units_shape")
    for value in (native, target, channel, scale, target_scale, output_scale):
        if not np.isfinite(value).all():
            raise ValueError("finite_original_arrays")
    if any(np.any(value <= 0) for value in (channel, scale, target_scale, output_scale)):
        raise ValueError("positive_frozen_units")
    fast = native[..., :224].reshape(2, 256, 8, 28) / channel
    slow = native[..., -2:].reshape(2, 256, 2)
    result = {"z": fast.reshape(512, 8, 28), "slow": slow.reshape(512, 2),
        "dz": fast[0] - fast[1], "ds": slow[0] - slow[1],
        "y": np.broadcast_to(target / target_scale, (2, 64, 4, 4)).reshape(512, 4).copy(),
        "lf": scale[:224].reshape(8, 28) / channel, "ls": scale[-2:].copy(),
        "q": target_scale.copy(), "u": output_scale.copy()}
    if any(not np.isfinite(value).all() for value in result.values()):
        raise ArithmeticError("finite_normalized_geometry")
    return result


def products(model, cost):
    began = time.perf_counter()
    value = np.einsum("dk,pko->pdo", model["basis"], model["heads"])
    cost["product_scalar_multiplies"] += 8 * 28 * 3 * 4
    cost["product_seconds"] += time.perf_counter() - began
    return value


def evaluate(g, coefficients, slow_head, cost, capture=None):
    began = time.perf_counter()
    prediction = np.einsum("npd,pdo->no", g["z"], coefficients) + g["slow"] @ slow_head
    mesh = np.einsum("mpd,pdo->mo", g["dz"], coefficients) + g["ds"] @ slow_head
    residual = prediction - g["y"]
    cost["objective_evaluations"] += 1
    cost["objective_label_residual_terms"] += residual.size
    cost["objective_prediction_scalar_multiplies"] += (512 + 256) * (8 * 28 + 2) * 4
    penalty = np.concatenate(((g["lf"][..., None] * coefficients).ravel(), (g["ls"][:, None] * slow_head).ravel()))
    data = float(np.sum(residual ** 2) / 512)
    mesh_term = float(MESH * np.sum(mesh ** 2) / 256)
    ridge = float(RIDGE * np.sum(penalty ** 2))
    risk = np.mean((residual.reshape(2, 64, 4, 4) * (g["q"] / g["u"])) ** 2, axis=(1, 2))
    saved = {"coefficients": coefficients.copy(), "slow_head": slow_head.copy(),
        "prediction_q": prediction, "data_residual_q": residual, "mesh_prediction_q": mesh,
        "penalty_parameters": penalty}
    capture_arrays(capture, saved, cost)
    record = {"J": data + mesh_term + ridge, "data": data, "mesh": mesh_term, "ridge": ridge,
        "risk_per_view_output": risk.tolist(), "risk_per_view_family": risk.reshape(2, 2, 2).mean(-1).tolist(),
        "risk_per_family": risk.reshape(2, 2, 2).mean((0, 2)).tolist()}
    if not np.isfinite(record["J"]) or any(not np.isfinite(value).all() for value in saved.values()):
        raise ArithmeticError("finite_actual_objective")
    record["seconds"] = time.perf_counter() - began
    cost["objective_seconds"] += record["seconds"]
    return record, saved


def initialize(basis, stored, feature_scale, output_scale, target_scale):
    head = stored * (output_scale / target_scale) / feature_scale[:, None]
    return {"basis": basis.copy(), "heads": head[:24].reshape(8, 3, 4), "slow": head[-2:].copy()}


def block_design(g, model, block):
    if block == "A":
        feature = np.column_stack(((g["z"] @ model["basis"]).reshape(512, 24), g["slow"]))
        mesh = np.column_stack(((g["dz"] @ model["basis"]).reshape(256, 24), g["ds"]))
        penalty = np.zeros((226, 26))
        for population in range(8):
            penalty[28 * population:28 * (population + 1), 3 * population:3 * (population + 1)] = g["lf"][population, :, None] * model["basis"]
        penalty[-2:, -2:] = np.diag(g["ls"])
        a = np.vstack((feature / np.sqrt(512), np.sqrt(MESH / 256) * mesh, np.sqrt(RIDGE) * penalty))
        b = np.vstack((g["y"] / np.sqrt(512), np.zeros((256 + 226, 4))))
        if a.shape != (994, 26) or b.shape != (994, 4):
            raise ValueError("A_block_shape")
    elif block == "B":
        def design(fast, slow):
            fast_part = np.einsum("npd,pko->ndko", fast, model["heads"]).transpose(0, 3, 1, 2).reshape(-1, 84)
            slow_part = (slow[:, None, :, None] * np.eye(4)[None, :, None, :]).reshape(-1, 8)
            return np.column_stack((fast_part, slow_part))
        feature, mesh = design(g["z"], g["slow"]), design(g["dz"], g["ds"])
        penalty = np.zeros((904, 92))
        penalty[:896, :84] = np.einsum("pd,pko,de->pdoek", g["lf"], model["heads"], np.eye(28)).reshape(896, 84)
        penalty[-8:, -8:] = np.diag(np.repeat(g["ls"], 4))
        a = np.vstack((feature / np.sqrt(512), np.sqrt(MESH / 256) * mesh, np.sqrt(RIDGE) * penalty))
        b = np.concatenate((g["y"].ravel() / np.sqrt(512), np.zeros(1024 + 904)))
        if a.shape != (3976, 92) or b.shape != (3976,):
            raise ValueError("B_block_shape")
    else:
        raise ValueError("fixed_block_name")
    return a, b


def solve(g, model, block, before_j, cost, capture=None):
    began = time.perf_counter()
    cost["attempted_solves"] += 1
    cost["attempted_" + block] += 1
    a, b = block_design(g, model, block)
    cost["design_seconds"] += time.perf_counter() - began
    cost["solver_rhs_label_equations"] += 2048
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ArithmeticError("finite_block_design")
    current = (np.vstack((model["heads"].reshape(24, 4), model["slow"])) if block == "A"
        else np.concatenate((model["basis"].ravel(), model["slow"].ravel())))
    design_residual = a @ current - b
    cost["design_identity_label_terms"] += 2048
    design_j = float(np.sum(design_residual ** 2))
    capture_arrays(capture, {"before_augmented_residual": design_residual}, cost)
    if abs(design_j - before_j) > 2e-10 * (1 + abs(before_j)):
        raise ArithmeticError("same_objective_augmented_design_identity")
    started = time.perf_counter()
    cost["lstsq_invocations"] += 1
    try:
        solution, returned_residual, rank, spectrum = np.linalg.lstsq(a, b, rcond=None)
    finally:
        solve_seconds = time.perf_counter() - started
        cost["lstsq_seconds"] += solve_seconds
    cost["completed_solves"] += 1
    capture_arrays(capture, {"solution": solution, "returned_lstsq_residual": returned_residual,
        "returned_rank": rank, "singular_values": spectrum}, cost)
    residual = a @ solution - b
    cost["solver_residual_label_terms"] += 2048
    stationarity = a.T @ residual
    capture_arrays(capture, {"augmented_residual": residual, "stationarity": stationarity}, cost)
    threshold = max(a.shape) * np.finfo(np.float64).eps * spectrum[0]
    result = {name: value.copy() for name, value in model.items()}
    if block == "A":
        result["heads"], result["slow"] = solution[:24].reshape(8, 3, 4), solution[-2:]
    else:
        result["basis"], result["slow"] = solution[:84].reshape(28, 3), solution[84:].reshape(2, 4)
    record = {"block": block, "design_shape": list(a.shape), "rhs_shape": list(b.shape), "rank": int(rank),
        "required_numerical_rank": a.shape[1], "default_rcond_threshold": float(threshold),
        "singular_values": spectrum.tolist(), "condition": float(spectrum[0] / spectrum[-1]) if spectrum[-1] else None,
        "returned_lstsq_residual": returned_residual.tolist(), "stationarity_linf": float(abs(stationarity).max()),
        "before_augmented_J": design_j, "before_objective_identity_error": abs(design_j - before_j),
        "after_augmented_J": float(np.sum(residual ** 2)),
        "lstsq_seconds": solve_seconds, "seconds": time.perf_counter() - began}
    record["numerically_full_rank"] = bool(rank == a.shape[1])
    if not all(np.isfinite(value).all() for value in result.values()):
        raise ArithmeticError("finite_solved_parameters")
    cost["solve_total_seconds"] += record["seconds"]
    return result, record, {"solution": solution, "before_augmented_residual": design_residual,
        "augmented_residual": residual, "stationarity": stationarity,
        "singular_values": spectrum, "returned_lstsq_residual": returned_residual}


def qr_transport(model, cost, capture=None):
    began = time.perf_counter()
    cost["attempted_rank_svd"] += 1
    try:
        singular = np.linalg.svd(model["basis"], compute_uv=False)
    finally:
        cost["rank_svd_seconds"] += time.perf_counter() - began
    capture_arrays(capture, {"basis_singular_values": singular}, cost)
    threshold = 28 * np.finfo(np.float64).eps * singular[0]
    record = {"singular_values": singular.tolist(), "threshold": float(threshold)}
    if singular[-1] <= threshold:
        return None, {**record, "status": "STOP_NUMERICAL_BASIS_RANK"}, {"basis_singular_values": singular}
    started = time.perf_counter()
    cost["attempted_qr"] += 1
    q, r = np.linalg.qr(model["basis"], mode="reduced")
    capture_arrays(capture, {"raw_Q": q, "raw_R": r}, cost)
    for column in range(3):
        if q[int(np.argmax(abs(q[:, column]))), column] < 0:
            q[:, column] *= -1
            r[column, :] *= -1
    result = {"basis": q, "heads": np.einsum("kl,plo->pko", r, model["heads"]), "slow": model["slow"].copy()}
    cost["qr_seconds"] += time.perf_counter() - started
    before, after = products(model, cost), products(result, cost)
    capture_arrays(capture, {"signed_Q": q, "signed_R": r, "before_products": before, "after_products": after}, cost)
    errors = {"basis_reconstruction_linf": float(abs(q @ r - model["basis"]).max()),
        "product_reconstruction_linf": float(abs(after - before).max()),
        "orthogonality_linf": float(abs(q.T @ q - np.eye(3)).max())}
    valid = (errors["basis_reconstruction_linf"] <= 2e-10 * (1 + float(abs(model["basis"]).max()))
        and errors["product_reconstruction_linf"] <= 2e-10 * (1 + float(abs(before).max()))
        and errors["orthogonality_linf"] <= 2e-12)
    return result if valid else None, {**record, **errors, "status": "PASS" if valid else "STOP_QR_TRANSPORT"}, {
        "basis_singular_values": singular, "Q": q, "R": r, "before_products": before, "after_products": after}

