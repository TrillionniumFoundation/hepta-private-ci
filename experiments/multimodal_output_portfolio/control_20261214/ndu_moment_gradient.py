"""Frozen finite-profile sensitivity checks; no training or model selection."""

import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parent
POINTS = np.array([[1.0, 0.0], [0.0, 1.0], [-1.0, -1.0]])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def coordinate_map(a):
    angle, first, second, shear = a
    c, s = math.cos(angle), math.sin(angle)
    rotation = np.array([[c, -s], [s, c]])
    scale = np.diag(np.exp([first, second]))
    upper = np.array([[1.0, shear], [0.0, 1.0]])
    derivatives = [np.array([[-s, -c], [c, -s]]) @ scale @ upper,
                   rotation @ np.diag([math.exp(first), 0.0]) @ upper,
                   rotation @ np.diag([0.0, math.exp(second)]) @ upper,
                   rotation @ scale @ np.array([[0.0, 1.0], [0.0, 0.0]])]
    return rotation @ scale @ upper, derivatives


def values(case, theta):
    logits = case["logits"] + case["probability_weights"] @ theta[:6]
    p = np.exp(logits - logits.max())
    p /= p.sum()
    u = np.tanh(case["terminal"] + np.einsum("iqk,k->iq", case["terminal_weights"], theta[:6]))
    r = np.tanh(case["running"] + case["running_weights"] @ theta[:6])
    transform, _ = coordinate_map(theta[6:10])
    m = POINTS @ transform.T + theta[10:12]
    return p, u, r, m


def moments(p, u, m):
    xi, centered_u = m - p @ m, u - p @ u
    sigma = xi.T @ (p[:, None] * xi)
    cross = centered_u.T @ (p[:, None] * xi)
    z = np.linalg.solve(sigma.T, cross.T).T
    return xi, centered_u, sigma, cross, z


def objective_from_variance(p, u, r, protocol):
    # Independent scalar oracle: no covariance matrix, regression or solve.
    eta, beta, dt = (protocol[k] for k in ("eta", "beta", "dt"))
    mu = p @ u[:, 0]
    return (1.0 - beta * dt) * mu + dt * (p @ r) - eta / 2.0 * (p @ (u[:, 0] - mu) ** 2)


def objective_from_solve(p, u, r, sigma, z, protocol):
    eta, beta, dt = (protocol[k] for k in ("eta", "beta", "dt"))
    return (1.0 - beta * dt) * (p @ u[:, 0]) + dt * (p @ r) - eta / 2.0 * (z[0] @ sigma @ z[0])


def check_case(case, theta, protocol):
    p, u, r, m = values(case, theta)
    xi, centered_u, sigma, cross, z = moments(p, u, m)
    dp, du, dr, dm = (np.zeros(shape) for shape in ((3, 12), (3, 3, 12), (3, 12), (3, 2, 12)))
    weights = case["probability_weights"]
    dp[:, :6] = p[:, None] * (weights - p @ weights)
    du[:, :, :6] = (1.0 - u ** 2)[:, :, None] * case["terminal_weights"]
    dr[:, :6] = (1.0 - r ** 2)[:, None] * case["running_weights"]
    _, transform_derivatives = coordinate_map(theta[6:10])
    for j, derivative in enumerate(transform_derivatives):
        dm[:, :, 6 + j] = POINTS @ derivative.T
    dm[:, 0, 10], dm[:, 1, 11] = 1.0, 1.0
    eta, beta, dt = (protocol[k] for k in ("eta", "beta", "dt"))
    mean_gradient = (1.0 - beta * dt) * (dp.T @ u[:, 0] + p @ du[:, 0, :])
    mean_gradient += dt * (dp.T @ r + p @ dr)
    gradient, incomplete, vjp, direct = (np.zeros(12) for _ in range(4))
    upstream = case["upstream"]
    h = np.linalg.solve(sigma, upstream.T).T
    covariance_adjoint = -(z.T @ h + h.T @ z) / 2.0
    derivative_sigmas, derivative_crosses, derivative_zs = [], [], []
    for k in range(12):
        ds = xi.T @ (dp[:, k, None] * xi)
        ds += dm[:, :, k].T @ (p[:, None] * xi) + xi.T @ (p[:, None] * dm[:, :, k])
        db = centered_u.T @ (dp[:, k, None] * xi)
        db += du[:, :, k].T @ (p[:, None] * xi) + centered_u.T @ (p[:, None] * dm[:, :, k])
        dz = np.linalg.solve(sigma.T, (db - z @ ds).T).T
        omitted = np.linalg.solve(sigma.T, db.T).T
        gradient[k] = mean_gradient[k] - eta / 2.0 * (2.0 * dz[0] @ sigma @ z[0] + z[0] @ ds @ z[0])
        incomplete[k] = mean_gradient[k] - eta / 2.0 * (2.0 * omitted[0] @ sigma @ z[0] + z[0] @ ds @ z[0])
        vjp[k] = np.sum(h * db) + np.sum(covariance_adjoint * ds)
        direct[k] = np.sum(upstream * dz)
        derivative_sigmas.append(ds)
        derivative_crosses.append(db)
        derivative_zs.append(dz)
    step = protocol["finite_difference_step"]
    fd, fd_vjp, fd_solve = (np.zeros(12) for _ in range(3))
    moment_fd_error = 0.0
    for k in range(12):
        offset = np.eye(12)[k] * step
        high, low = values(case, theta + offset), values(case, theta - offset)
        hm, lm = moments(high[0], high[1], high[3]), moments(low[0], low[1], low[3])
        fd[k] = (objective_from_variance(*high[:3], protocol) - objective_from_variance(*low[:3], protocol)) / (2.0 * step)
        fd_vjp[k] = np.sum(upstream * (hm[4] - lm[4])) / (2.0 * step)
        fd_solve[k] = (objective_from_solve(*high[:3], hm[2], hm[4], protocol)
                       - objective_from_solve(*low[:3], lm[2], lm[4], protocol)) / (2.0 * step)
        for analytic, upper, lower in ((derivative_sigmas[k], hm[2], lm[2]),
                                       (derivative_crosses[k], hm[3], lm[3]),
                                       (derivative_zs[k], hm[4], lm[4])):
            moment_fd_error = max(moment_fd_error, float(np.max(np.abs(analytic - (upper - lower) / (2.0 * step)))))
    value = objective_from_solve(p, u, r, sigma, z, protocol)
    oracle = objective_from_variance(p, u, r, protocol)
    residual = centered_u - xi @ z.T
    checks = {
        "objective_oracle_error": abs(float(value - oracle)),
        "linear_solve_residual": float(np.max(np.abs(z @ sigma - cross))),
        "representation_residual": float(np.max(np.abs(residual))),
        "conditional_centering_error": float(np.max(np.abs(p @ xi))),
        "probability_derivative_mass_error": float(np.max(np.abs(dp.sum(axis=0)))),
        "gradient_oracle_fd_error": float(np.max(np.abs(gradient - fd))),
        "gradient_solve_fd_error": float(np.max(np.abs(gradient - fd_solve))),
        "moment_fd_error": moment_fd_error,
        "multiutility_vjp_fd_error": float(np.max(np.abs(vjp - fd_vjp))),
        "multiutility_vjp_duality_error": float(np.max(np.abs(vjp - direct))),
        "coordinate_total_derivative_error": float(np.max(np.abs(gradient[6:]))),
        "coordinate_solve_fd_error": float(np.max(np.abs(fd_solve[6:])))
    }
    negative_error = float(np.max(np.abs(incomplete - fd)))
    eigenvalues = np.linalg.eigvalsh(sigma)
    passed = eigenvalues[0] >= protocol["minimum_eigenvalue"] and np.linalg.cond(sigma) <= protocol["maximum_condition_number"]
    passed = bool(passed and all(error <= protocol["tolerances"][key] for key, error in checks.items()))
    return {"status": "PASS" if passed else "FAIL", "theta": theta.tolist(), "probabilities": p.tolist(),
            "covariance": sigma.tolist(), "z_multiutility": z.tolist(), "upstream": upstream.tolist(),
            "covariance_minimum_eigenvalue": float(eigenvalues[0]), "condition_number": float(np.linalg.cond(sigma)),
            "objective": float(value), "variance_oracle": float(oracle), "checks": checks,
            "gradient": gradient.tolist(), "independent_oracle_fd": fd.tolist(),
            "multiutility_vjp": vjp.tolist(), "multiutility_vjp_fd": fd_vjp.tolist(),
            "negative_control_gradient": incomplete.tolist(), "negative_control_maximum_error": negative_error,
            "negative_control_detected": negative_error > protocol["negative_control_threshold"]}


def orthogonal_residual(protocol):
    p = np.full(4, 0.25)
    m = np.array([[1.0, 1.0], [1.0, -1.0], [-1.0, 1.0], [-1.0, -1.0]])
    u = np.prod(m, axis=1)[:, None]
    xi, centered_u, sigma, cross, z = moments(p, u, m)
    residual = centered_u[:, 0] - xi @ z[0]
    variance = float(p @ residual ** 2)
    return {"probabilities": p.tolist(), "increments": m.tolist(), "utility": u[:, 0].tolist(),
            "covariance": sigma.tolist(), "cross_moment": cross.tolist(), "z": z.tolist(),
            "solve_residual": float(np.max(np.abs(z @ sigma - cross))),
            "orthogonal_cross_moment": (residual @ (p[:, None] * xi)).tolist(),
            "unexplained_variance": variance, "projected_quadratic_penalty": 0.0,
            "full_variance_penalty": -protocol["eta"] / 2.0 * variance,
            "status": "EXPECTED_NONZERO_ORTHOGONAL_RESIDUAL" if variance == 1.0 else "FAIL"}


def main():
    clock, cpu = time.perf_counter(), time.process_time()
    protocol_path = ROOT / "MOMENT_GRADIENT_PROTOCOL.json"
    protocol = json.loads(protocol_path.read_text())
    if digest(Path(__file__)) != protocol["source_sha256"]:
        raise RuntimeError("Frozen source hash mismatch")
    if digest(ROOT.parents[2] / protocol["specification"]["path"]) != protocol["specification"]["sha256"]:
        raise RuntimeError("Frozen specification hash mismatch")
    rng = np.random.default_rng(protocol["seed"])
    records = []
    for index in range(protocol["cases"]):
        case = {"logits": rng.normal(0.0, 0.2, 3), "probability_weights": rng.normal(0.0, 0.25, (3, 6)),
                "terminal": rng.normal(0.0, 0.3, (3, 3)), "terminal_weights": rng.normal(0.0, 0.25, (3, 3, 6)),
                "running": rng.normal(0.0, 0.2, 3), "running_weights": rng.normal(0.0, 0.25, (3, 6)),
                "upstream": rng.normal(0.0, 0.7, (3, 2))}
        theta = rng.normal(0.0, 0.2, 12)
        try:
            record = check_case(case, theta, protocol)
        except Exception as error:
            record = {"status": "ERROR", "exception": type(error).__name__, "message": str(error)}
        records.append({"context": index, **record})
    complete = [record for record in records if "checks" in record]
    maxima = {key: max(record["checks"][key] for record in complete) for key in protocol["tolerances"]} if complete else {}
    counterexample = orthogonal_residual(protocol)
    detected = sum(record.get("negative_control_detected", False) for record in records)
    passed = all(record["status"] == "PASS" for record in records) and detected >= protocol["minimum_detected_negative_controls"]
    passed = passed and counterexample["status"] == "EXPECTED_NONZERO_ORTHOGONAL_RESIDUAL"
    attempt = {"status": "PASS" if passed else "FAIL", "protocol_sha256": digest(protocol_path),
               "source_sha256": digest(Path(__file__)), "specification": protocol["specification"],
               "software": {"python": platform.python_version(), "numpy": np.__version__},
               "execution": {"training_updates": 0, "cases": len(records), "complete_cases": len(complete),
                             "parameter_coordinates_per_case": 12, "centered_difference_pairs": len(complete) * 12,
                             "multiutility_rows": 3, "orthogonal_residual_fixtures": 1,
                             "wall_seconds": time.perf_counter() - clock, "cpu_seconds": time.process_time() - cpu},
               "maximum_errors": maxima, "negative_controls_detected": detected,
               "maximum_negative_control_error": max((r.get("negative_control_maximum_error", 0.0) for r in records), default=0.0),
               "records": records, "orthogonal_residual": counterexample,
               "scope": "Analytic finite-profile derivatives; no general NDU optimality, recursive training, Q32 derivative or media-model efficacy."}
    result_path = ROOT / "MOMENT_GRADIENT_RESULTS.json"
    results = json.loads(result_path.read_text()) if result_path.exists() else {"schema": "hepta.ndu.moment-gradient.results.v1", "attempts": []}
    results["attempts"].append(attempt)
    encoded = json.dumps(results, indent=2, allow_nan=False) + "\n"
    if len(encoded.encode()) > protocol["maximum_result_bytes"]:
        raise RuntimeError("Result size cap exceeded; existing attempts retained")
    result_path.write_text(encoded)
    print(json.dumps({key: attempt[key] for key in ("status", "execution", "maximum_errors", "negative_controls_detected", "maximum_negative_control_error")}, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
