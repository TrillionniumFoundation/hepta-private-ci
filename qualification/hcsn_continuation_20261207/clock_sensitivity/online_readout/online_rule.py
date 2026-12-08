"""Prefrozen ambient decoder updates with observed old-TRAIN interference."""
import time

import numpy as np


METHODS = ("full_nlms", "fixed_projection", "oja_projection")
RANK = 6
SAMPLES_PER_FRAME = 8  # Four members at both physical resolutions.
INTERVAL = .025 / SAMPLES_PER_FRAME
ALPHA = -np.expm1(-10. * INTERVAL)
OJA_RATE = .5
EPSILON = 1e-12


def basis(design):
    began = time.perf_counter()
    _, singular, right = np.linalg.svd(design.reshape(-1, 26), full_matrices=False)
    u = right[:RANK].T.copy()
    for column in range(RANK):
        pivot = int(np.argmax(abs(u[:, column])))
        if u[pivot, column] < 0:
            u[:, column] *= -1
    return u, singular, time.perf_counter() - began


def oja(u, x):
    normalized = x / np.sqrt(np.dot(x, x) + EPSILON)
    z = u.T @ normalized
    tangent = np.outer(normalized, z) - u @ np.outer(z, z)
    q, r = np.linalg.qr(u + INTERVAL * OJA_RATE * tangent, mode="reduced")
    if np.any(abs(np.diag(r)) < 1e-14):
        raise ArithmeticError("singular_oja_retraction")
    q *= np.where(np.diag(r) < 0, -1., 1.)
    if np.max(abs(q.T @ q - np.eye(RANK))) > 2e-12:
        raise ArithmeticError("oja_orthonormality")
    return q


def metrics(x, y, weight):
    prediction = x @ weight
    error = prediction - y
    mse = np.mean(error * error, axis=-2)
    half = len(x) // 2
    mesh = np.mean((prediction[:half] - prediction[half:]) ** 2, axis=-2)
    return mse, mesh


def learn(method, feature, target, initial_weight, initial_basis, old_x, old_y):
    """No validation/future labels; same sample ordering and QR work in all arms."""
    if method not in METHODS or feature.shape != (2, 64, 4, 26) or target.shape != (64, 4, 4):
        raise ValueError("prefrozen_online_dimensions")
    began = time.perf_counter()
    weight = initial_weight.copy()
    fixed = initial_basis.copy()
    tracked = initial_basis.copy()
    before_mse, before_mesh = metrics(old_x, old_y, initial_weight)
    if np.max(before_mesh) > 1e-4:
        raise ValueError("old_train_mesh_not_admitted")
    floor = 128 * np.finfo(float).eps * np.maximum(1., abs(before_mse))
    records = []
    prequential = np.empty((64, 2, 4, 4))
    qr_seconds = guard_seconds = update_seconds = 0.
    for frame in range(64):
        # Predict the complete frame before any label in this frame is released.
        prequential[frame] = feature[:, frame] @ weight
        for view in range(2):
            for member in range(4):
                x = feature[view, frame, member]
                y = target[frame, member]
                protected = weight.tobytes()
                prediction = x @ weight
                started = time.perf_counter()
                tracked = oja(tracked, x)
                qr_seconds += time.perf_counter() - started
                if weight.tobytes() != protected or not np.array_equal(x @ weight, prediction):
                    raise ArithmeticError("unlabelled_basis_drift_changed_prediction")
                started = time.perf_counter()
                u = tracked if method == "oja_projection" else fixed
                direction = x.copy() if method == "full_nlms" else u @ (u.T @ x)
                q = float(np.dot(x, direction))
                if q < -1e-12:
                    raise ArithmeticError("negative_projection_energy")
                error = prediction - y
                delta = -ALPHA * np.outer(direction, error) / (q + EPSILON)
                proposal = weight + delta
                expected = error * (1 - ALPHA * q / (q + EPSILON))
                actual = x @ proposal - y
                residual_error = float(np.max(abs(expected - actual)))
                tolerance = 2e-12 + 2e-11 * max(1., float(abs(error).max()))
                if residual_error > tolerance or np.dot(actual, actual) > np.dot(error, error) + tolerance:
                    raise ArithmeticError("labelled_residual_lemma_failed")
                interference = (old_x @ direction)[..., None] * (-ALPHA * error / (q + EPSILON))
                checked = old_x @ proposal - old_x @ weight
                interference_error = float(np.max(abs(checked - interference)))
                if interference_error > tolerance:
                    raise ArithmeticError("old_input_interference_formula_failed")
                update_seconds += time.perf_counter() - started
                started = time.perf_counter()
                old_mse, old_mesh = metrics(old_x, old_y, proposal)
                accepted = bool(np.all(old_mse <= 1.05 * before_mse + floor) and np.max(old_mesh) <= 1e-4)
                guard_seconds += time.perf_counter() - started
                if accepted:
                    weight = proposal
                records.append({"frame": frame, "view": view, "member": member,
                                "accepted": accepted, "proposed_delta_norm": float(np.linalg.norm(delta)),
                                "current_residual_formula_error": residual_error,
                                "old_interference_formula_error": interference_error,
                                "maximum_proposed_old_prediction_change": float(abs(interference).max()),
                                "old_train_maximum_mse_ratio": float(np.max(old_mse / np.maximum(before_mse, 1e-300))),
                                "old_train_maximum_mesh_nmse": float(old_mesh.max())})
    if not np.isfinite(weight).all():
        raise ArithmeticError("nonfinite_learned_weight")
    return {"weight": weight, "basis": tracked, "fixed_basis": fixed, "prequential": prequential,
            "records": records, "cost": {"label_updates_attempted": len(records),
            "label_updates_accepted": sum(r["accepted"] for r in records), "qr_factorizations": len(records),
            "label_updates_rejected": sum(not r["accepted"] for r in records),
            "prelabel_frame_predictions": 64, "prelabel_member_view_predictions": 512,
            "current_sample_prediction_matmuls": 3 * len(records),
            "old_training_prediction_batched_matmuls": 1 + 3 * len(records),
            "old_training_rows_per_batched_matmul": int(np.prod(old_x.shape[:-1])),
            "old_training_direction_products": len(records), "proposal_guard_evaluations": len(records),
            "qr_seconds": qr_seconds, "update_seconds": update_seconds, "train_guard_seconds": guard_seconds,
            "seconds": time.perf_counter() - began, "extra_control_qr": method != "oja_projection"},
            "weight_change_norm": float(np.linalg.norm(weight - initial_weight)),
            "basis_projector_change_norm": float(np.linalg.norm(tracked @ tracked.T - fixed @ fixed.T))}
