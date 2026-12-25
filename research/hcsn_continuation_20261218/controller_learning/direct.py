"""Linear controller identification from boundaries and known physical replay."""

import numpy as np

from known import observation, pack, replay


def inverse_target(known, boundary, radius):
    if not 0 < radius < 1:
        raise ValueError("strict inverse chart radius must lie between zero and one")
    b = np.asarray(boundary, dtype=float)
    normalized = np.diff(b, axis=0) / (known.profile.dt * known.velocity)
    if not np.isfinite(normalized).all() or np.any(np.abs(normalized) >= radius):
        raise ValueError("observed boundary increments leave the declared inverse chart")
    return np.arctanh(normalized), float(np.max(np.abs(normalized)))


def solve_design(known, X, Y):
    X, Y = np.asarray(X), np.asarray(Y)
    scale = np.linalg.norm(X, axis=0)
    if np.any(scale == 0):
        return {"status": "zero_column", "columns": X.shape[1]}
    coef, _, rank, singular = np.linalg.lstsq(X / scale, Y, rcond=None)
    raw_singular = np.linalg.svd(X, compute_uv=False)
    record = {"rank": int(rank), "design_shape": list(X.shape),
              "column_scales": scale.tolist(), "scaled_singular_values": singular.tolist(),
              "raw_singular_values": raw_singular.tolist()}
    if rank < X.shape[1]:
        return dict(record, status="rank_deficient")
    rows = (coef / scale[:, None]).T
    c, k = known.cells, known.inputs
    controller = {"boundary_weights": rows[:, :c], "flux_weights": rows[:, c:2*c],
                  "input_weights": rows[:, 2*c:2*c+k], "bias": rows[:, -1]}
    return dict(record, status="identified", vector=pack(controller), rows=rows,
                scaled_condition=float(singular[0] / singular[-1]),
                raw_condition=float(raw_singular[0] / raw_singular[-1]),
                inverse_target_rmse=float(np.sqrt(np.mean((X @ rows.T - Y) ** 2))))


def fit_boundaries(known, observed, radius, counts):
    """Inputs are known physics, observed all-node boundaries and known drives."""
    features, targets, replays, maxima = [], [], [], []
    for item in observed:
        o = observation(known, item["boundary"], item["inputs"])
        target, maximum = inverse_target(known, o["boundary"], radius)
        result = replay(known, o, counts)
        features.append(result["features"])
        targets.append(target)
        replays.append(result)
        maxima.append(maximum)
    X, Y = np.concatenate(features), np.concatenate(targets)
    result = solve_design(known, X, Y)
    return dict(result, design=X, target=Y, replay=replays,
                maximum_normalized_increment=max(maxima))

