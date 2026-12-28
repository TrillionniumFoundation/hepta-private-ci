#!/usr/bin/env python3
"""Independent synthetic checks of standard parameter-block Gramian identities."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

HERE = Path(__file__).resolve().parent
SEED = 20261219
RTOL, ATOL, RCOND = 1e-10, 1e-11, 1e-12
SVD_RCOND = float(np.sqrt(RCOND))  # Eigenvalues of K are squared singular values of A.


def norm(value):
    return float(np.linalg.norm(value, ord=2))


def close(left, right):
    np.testing.assert_allclose(left, right, rtol=RTOL, atol=ATOL)


def block_diag(blocks):
    width = sum(q.shape[0] for q in blocks)
    result = np.zeros((width, width))
    at = 0
    for q in blocks:
        size = q.shape[0]
        result[at:at + size, at:at + size] = q
        at += size
    return result


def metrics(rng, widths):
    answer = []
    for width in widths:
        a = rng.normal(size=(width, width))
        answer.append(a.T @ a + 0.7 * np.eye(width))
    return answer


def owner_solve(js, qs, r):
    """Logical block algebra only; no worker/transport or physical execution."""
    inverse_columns = [np.linalg.solve(q, j.T) for j, q in zip(js, qs)]
    parts = [j @ b for j, b in zip(js, inverse_columns)]
    k = sum(parts)
    values, vectors = np.linalg.eigh((k + k.T) / 2)
    cutoff = RCOND * max(float(values[-1]), np.finfo(float).tiny)
    assert float(values[0]) >= -ATOL * max(1.0, norm(k))
    keep = values > cutoff
    nu = vectors[:, keep] @ ((vectors[:, keep].T @ r) / values[keep])
    delta = np.concatenate([b @ nu for b in inverse_columns])
    return {"delta": delta, "nu": nu, "k": k, "parts": parts,
            "rank": int(keep.sum()), "cutoff": cutoff, "eigenvalues": values}


def central_oracle(j, q, r):
    # Independent parameter-space whitening + SVD least squares, no kernel solve.
    cholesky = np.linalg.cholesky(q)
    a = np.linalg.solve(cholesky, j.T).T
    y, _, _, _ = np.linalg.lstsq(a, r, rcond=SVD_RCOND)
    return np.linalg.solve(cholesky.T, y), a, cholesky


def full_rank_check(rng):
    widths, m = [5, 4, 6], 4
    js = [rng.normal(size=(m, width)) for width in widths]
    qs = metrics(rng, widths)
    j, q = np.concatenate(js, axis=1), block_diag(qs)
    r = 0.1 * rng.normal(size=m)
    solved = owner_solve(js, qs, r)
    d, nu, k = solved["delta"], solved["nu"], solved["k"]
    reference, a, cholesky = central_oracle(j, q, r)
    close(k, j @ np.linalg.solve(q, j.T))
    close(d, reference)
    close(j @ d, r)
    close(q @ d, j.T @ nu)
    candidate = rng.normal(size=sum(widths))
    null_y = candidate - np.linalg.lstsq(a, a @ candidate, rcond=SVD_RCOND)[0]
    null_delta = np.linalg.solve(cholesky.T, null_y)
    close(j @ null_delta, np.zeros(m))
    energy = 0.5 * float(d @ q @ d)
    increment = 0.5 * float((d + null_delta) @ q @ (d + null_delta)) - energy
    close(increment, 0.5 * float(null_delta @ q @ null_delta))
    assert increment > 0
    return {"case": "full_rank_parameter_blocks", "passed": True, "m": m,
            "widths": widths, "rank": solved["rank"],
            "kernel_vs_central_error": norm(k - j @ np.linalg.solve(q, j.T)),
            "delta_vs_independent_svd_error": norm(d - reference),
            "primal_residual": norm(j @ d - r),
            "stationarity_residual": norm(q @ d - j.T @ nu),
            "energy": energy, "nullspace_perturbation_energy_increase": increment}


def deficient_check(rng):
    base = rng.normal(size=(3, 9))
    j = np.vstack([base, base[0] + 2 * base[1]])
    js, qs = [j[:, :4], j[:, 4:]], metrics(rng, [4, 5])
    q = block_diag(qs)
    r = j @ rng.normal(size=9)
    good = owner_solve(js, qs, r)
    reference, _, _ = central_oracle(j, q, r)
    close(good["delta"], reference)
    close(j @ good["delta"], r)
    left, _, _ = np.linalg.svd(j, full_matrices=True)
    unreachable = left[:, -1]
    close(j.T @ unreachable, np.zeros(9))
    bad_target = r + 0.2 * unreachable
    projected = owner_solve(js, qs, bad_target)
    close(j @ projected["delta"], r)
    close(j @ projected["delta"] - bad_target, -0.2 * unreachable)
    assert good["rank"] == projected["rank"] == 3
    return {"case": "rank_deficiency_and_feasibility", "passed": True,
            "rank": good["rank"], "feasible_residual": norm(j @ good["delta"] - r),
            "unreachable_target_component": 0.2,
            "infeasible_projection_residual": norm(j @ projected["delta"] - bad_target),
            "interpretation": "Projection only; the inconsistent equality has no solution"}


def row_partition_counterexample():
    j = np.array([[1.0], [1.0]])
    r = np.ones(2)
    true_k = j @ j.T
    true_nu = np.linalg.pinv(true_k, rcond=RCOND) @ r
    wrong_k = np.eye(2)  # Drops cross-data-block terms.
    wrong_nu = np.linalg.solve(wrong_k, r)
    true_delta, wrong_delta = j.T @ true_nu, j.T @ wrong_nu
    close(true_delta, [1.0])
    close(wrong_delta, [2.0])
    close(j @ true_delta, r)
    wrong_residual = norm(j @ wrong_delta - r)
    close(wrong_residual, np.sqrt(2.0))
    return {"case": "data_row_partition_counterexample", "passed": True,
            "jacobian": j.tolist(), "target": r.tolist(),
            "true_kernel": true_k.tolist(), "wrong_block_diagonal_kernel": wrong_k.tolist(),
            "true_delta": true_delta.tolist(), "wrong_delta": wrong_delta.tolist(),
            "wrong_residual": wrong_residual,
            "interpretation": "Equal-sized local row kernels do not sum into the original output-space kernel"}

def jacobian_aggregation_check():
    e = np.array([[0.03, 0.04]])
    eps = [norm(e[:, :1]), norm(e[:, 1:])]
    aggregate = float(np.sqrt(sum(value * value for value in eps)))
    actual = norm(e)
    direction = np.array([0.6, 0.8])
    close(actual, aggregate)
    close(norm(e @ direction), aggregate * norm(direction))
    assert actual > max(eps)
    whitened = e / np.sqrt(np.array([[4.0, 1.0]]))
    weighted_parts = [norm(whitened[:, :1]), norm(whitened[:, 1:])]
    weighted_bound = float(np.sqrt(sum(x * x for x in weighted_parts)))
    close(norm(whitened), weighted_bound)
    return {"case": "jacobian_error_aggregation", "passed": True,
            "local_eps": eps, "actual_global_operator_error": actual,
            "sqrt_sum_square_bound": aggregate, "incorrect_max_only_bound": max(eps),
            "metric_whitened_bound": weighted_bound, "sharpness_ratio": actual / aggregate}


def rank_change_counterexample():
    epsilon = 1e-6
    actual_j = np.zeros((1, 1))
    approximate_j = np.array([[epsilon]])
    r = np.ones(1)
    solved = owner_solve([approximate_j], [np.eye(1)], r)
    d = solved["delta"]
    close(approximate_j @ d, r)
    true_residual = norm(actual_j @ d - r)
    close(true_residual, 1.0)
    close(epsilon * norm(d), 1.0)
    return {"case": "small_jacobian_error_is_not_small_solution_error", "passed": True,
            "epsilon": epsilon, "step_norm": norm(d),
            "computed_linear_residual": norm(approximate_j @ d - r),
            "true_output_residual": true_residual, "jacobian_error_times_step": epsilon * norm(d),
            "interpretation": "Rank/singular-value control or a trust region is needed; small epsilon alone is insufficient"}


def nonlinear_composite_check(rng):
    widths, m, n = [3, 5], 3, 8
    theta = (0.2 * rng.normal(size=n)).astype("<f4").astype(np.float64)
    a = rng.normal(size=(m, n))
    hessians = []
    for index in range(m):
        raw = rng.normal(size=(n, n))
        symmetric = (raw + raw.T) / 2
        hessians.append(symmetric * (0.03 * (index + 1) / norm(symmetric)))
    hs = np.asarray(hessians)
    lipschitz = float(np.sqrt(sum(norm(h) ** 2 for h in hs)))

    def forward(x):
        return a @ x + 0.5 * np.einsum("i,kij,j->k", x, hs, x)

    true_j = a + np.einsum("kij,j->ki", hs, theta)
    exact_parts = [true_j[:, :3], true_j[:, 3:]]
    errors = []
    for width, epsilon in zip(widths, [0.001, 0.002]):
        raw = rng.normal(size=(m, width))
        errors.append(raw * (epsilon / norm(raw)))
    js = [j - e for j, e in zip(exact_parts, errors)]
    approximate_j = np.concatenate(js, axis=1)
    qs = metrics(rng, widths)
    k = sum(j @ np.linalg.solve(q, j.T) for j, q in zip(js, qs))
    direction = rng.normal(size=m)
    direction /= norm(direction)
    k_used = k + 1e-7 * np.outer(direction, direction)
    target = 0.08 * rng.normal(size=m)
    nu = np.linalg.solve(k_used, target) + 1e-6 * np.array([1.0, -2.0, 0.5])
    local_errors, delta_parts = [], []
    for index, (j, q) in enumerate(zip(js, qs)):
        raw = rng.normal(size=q.shape[0])
        injected = raw * (2e-6 * (index + 1) / norm(raw))
        d = np.linalg.solve(q, j.T @ nu + injected)
        delta_parts.append(d)
        local_errors.append(q @ d - j.T @ nu)
    delta = np.concatenate(delta_parts)
    encoded_f32 = np.asarray(theta + delta, dtype="<f4").tobytes()
    installed = np.frombuffer(encoded_f32, dtype="<f4").astype(np.float64)
    np.testing.assert_array_equal(installed.astype("<f4").view("<u4"),
                                  np.frombuffer(encoded_f32, dtype="<u4"))
    u = installed - theta
    installation = u - delta
    assert norm(installation) > 0
    s = k_used @ nu - target
    kernel_error = k_used - k
    corrections = [j @ np.linalg.solve(q, b) for j, q, b in zip(js, qs, local_errors)]
    local_bound = sum(norm(np.linalg.solve(q, j.T).T) * norm(b)
                      for j, q, b in zip(js, qs, local_errors))
    linear_bound = norm(s) + norm(kernel_error) * norm(nu) + local_bound
    linear_actual = approximate_j @ delta - target
    close(linear_actual, s - kernel_error @ nu + sum(corrections))
    assert norm(linear_actual) <= linear_bound + ATOL
    eps = float(np.sqrt(sum(norm(e) ** 2 for e in errors)))
    assert norm(true_j - approximate_j) <= eps + ATOL
    remainder = 0.5 * np.einsum("i,kij,j->k", u, hs, u)
    nonlinear_bound = 0.5 * lipschitz * norm(u) ** 2
    assert norm(remainder) <= nonlinear_bound + ATOL
    actual = forward(installed) - forward(theta) - target
    decomposition = (s - kernel_error @ nu + sum(corrections)
                     + approximate_j @ installation
                     + (true_j - approximate_j) @ u + remainder)
    close(actual, decomposition)
    installation_bound = norm(approximate_j @ installation)
    jacobian_bound = eps * norm(u)
    total_bound = linear_bound + installation_bound + jacobian_bound + nonlinear_bound
    assert norm(actual) <= total_bound + ATOL
    assert total_bound < norm(target)
    return {"case": "nonlinear_and_installation_residual_composition", "passed": True,
            "m": m, "widths": widths, "target_norm": norm(target),
            "step_norm": norm(delta), "effective_installed_step_norm": norm(u),
            "global_jacobian_eps_upper": eps,
            "measured_global_jacobian_error": norm(true_j - approximate_j),
            "dual_linear_solve_residual": norm(s), "kernel_assembly_error": norm(kernel_error),
            "kernel_error_times_dual_norm": norm(kernel_error) * norm(nu),
            "local_solve_residual_norms": [norm(b) for b in local_errors],
            "local_solve_contribution_upper": local_bound,
            "primal_linear_residual": norm(linear_actual), "linear_residual_upper": linear_bound,
            "installation_parameter_error": norm(installation),
            "installation_output_contribution": installation_bound,
            "jacobian_error_contribution_upper": jacobian_bound,
            "jacobian_lipschitz_constant": lipschitz,
            "nonlinear_remainder_actual": norm(remainder),
            "nonlinear_remainder_upper": nonlinear_bound,
            "installed_true_forward_residual": norm(actual),
            "composed_residual_upper": total_bound,
            "residual_to_bound_ratio": norm(actual) / total_bound,
            "decomposition_identity_error": norm(actual - decomposition),
            "binary32_bytes": len(encoded_f32),
            "binary32_sha256": hashlib.sha256(encoded_f32).hexdigest(),
            "installation_scope": "Synthetic IEEE binary32 byte round-trip, not a real model installation"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE / "RESULTS.json")
    args = parser.parse_args()
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    assert protocol["seed"] == SEED
    assert protocol["pseudoinverse_relative_eigenvalue_cutoff"] == RCOND
    assert protocol["central_whitened_svd_relative_singular_value_cutoff"] == SVD_RCOND
    started = time.perf_counter()
    rng = np.random.default_rng(SEED)
    checks = [full_rank_check(rng), deficient_check(rng), row_partition_counterexample(),
              jacobian_aggregation_check(), rank_change_counterexample(),
              nonlinear_composite_check(rng)]
    result = {
        "schema": "hepta.parameter-block-gramian-synthetic-result.v1",
        "seed": SEED, "passed": True, "checks_passed": len(checks), "checks": checks,
        "wall_seconds": time.perf_counter() - started,
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "remote_calls": 0, "physical_owner_workers": 0,
        "source_sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                          for name in ["PROTOCOL.json", Path(__file__).name]},
        "claims": {"global_pft_theorem": False, "physical_decentralized_training": False,
                   "speedup": False, "fresh_holdout": False, "real_model": False},
    }
    encoded = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(encoded)
    print(json.dumps({"passed": True, "checks": len(checks), "wall_seconds": result["wall_seconds"],
                      "result_file": args.output.name}, sort_keys=True))


if __name__ == "__main__":
    main()

