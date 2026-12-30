"""Fixed, model-free checks of THEORY_ZH.md; does not import the root solver."""

import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np


SEED = 202612309712
ABS_TOL = 2e-11
CHECKS = []
CASES = {}


def check(name, condition, **values):
    CHECKS.append(dict(name=name, passed=bool(condition), **values))


def close(name, left, right, tol=ABS_TOL):
    error = float(np.linalg.norm(np.asarray(left) - np.asarray(right)))
    scale = max(1.0, float(np.linalg.norm(left)), float(np.linalg.norm(right)))
    check(name, error <= tol * scale, error=error, tolerance=tol * scale)


def bounded(name, value, bound):
    slack = ABS_TOL * max(1.0, abs(float(value)), abs(float(bound)))
    check(name, value <= bound + slack, value=float(value), bound=float(bound),
          numerical_slack=slack)


def objective(a, y, z, ridge, metric=None):
    metric = np.eye(a.shape[1]) if metric is None else metric
    return float((np.sum((a @ z - y) ** 2)
                  + ridge * np.sum(z * (metric @ z))) / 2)


def metric_norm(z, metric):
    return math.sqrt(max(0.0, float(np.sum(z * (metric @ z)))))


def oracle(a, y, ridge=0.0, radius=None, metric=None):
    """Small dense KKT oracle: normal equations; no production SVD path."""
    d = a.shape[1]
    metric = np.eye(d) if metric is None else metric
    gram, rhs = a.T @ a, a.T @ y
    if radius == 0:
        return np.zeros((d, y.shape[1])), None
    if ridge > 0:
        z0 = np.linalg.solve(gram + ridge * metric, rhs)
    else:
        factor = np.linalg.cholesky(metric)
        whitened = np.linalg.solve(factor, a.T).T
        z0 = np.linalg.solve(factor.T, np.linalg.lstsq(whitened, y, rcond=1e-12)[0])
    if radius is None or metric_norm(z0, metric) <= radius:
        return z0, 0.0
    lower, upper = 0.0, 1.0
    while metric_norm(np.linalg.solve(gram + (ridge + upper) * metric, rhs), metric) > radius:
        upper *= 2.0
    for _ in range(120):
        mid = (lower + upper) / 2.0
        if mid == lower or mid == upper:
            break
        z = np.linalg.solve(gram + (ridge + mid) * metric, rhs)
        if metric_norm(z, metric) > radius:
            lower = mid
        else:
            upper = mid
    return np.linalg.solve(gram + (ridge + upper) * metric, rhs), upper


def svd_formula(a, y, alpha):
    u, singular, vt = np.linalg.svd(a, full_matrices=False)
    gain = singular / (singular ** 2 + alpha)
    return vt.T @ (gain[:, None] * (u.T @ y))


def main():
    started = time.perf_counter()
    rng = np.random.default_rng(SEED)
    a = rng.normal(size=(7, 4))
    y = rng.normal(size=(7, 3))
    ridge = 0.17
    z0, _ = oracle(a, y, ridge)
    close("svd_matches_dense_normal_equations", svd_formula(a, y, ridge), z0)
    alphas = np.array([0.001, 0.01, 0.03, 0.2, 1.0, 10.0])
    path = [svd_formula(a, y, alpha) for alpha in alphas]
    norms = [float(np.linalg.norm(z)) for z in path]
    residuals = [float(np.linalg.norm(a @ z - y)) for z in path]
    check("path_norm_strictly_decreases", np.all(np.diff(norms) < 0))
    check("path_residual_increases", np.all(np.diff(residuals) > 0))
    u, sigma, _ = np.linalg.svd(a, full_matrices=False)
    projected = u.T @ y
    b = np.sum(projected ** 2, axis=1)
    expected_norms = [np.sum(sigma ** 2 * b / (sigma ** 2 + alpha) ** 2) for alpha in alphas]
    close("spectral_norm_identity", np.square(norms), expected_norms)
    radius = 0.27 * np.linalg.norm(z0)
    z, mu = oracle(a, y, ridge, radius)
    close("active_constraint_radius", np.linalg.norm(z), radius)
    close("active_constraint_stationarity", a.T @ (a @ z - y) + (ridge + mu) * z, np.zeros_like(z))
    close("active_constraint_matches_svd_path", z, svd_formula(a, y, ridge + mu))
    dual = (np.sum(y ** 2) - np.sum(sigma[:, None] ** 2 * projected ** 2
            / (sigma[:, None] ** 2 + ridge + mu)) - mu * radius ** 2) / 2
    close("active_constraint_strong_duality", objective(a, y, z, ridge), dual)
    competitors = rng.normal(size=(128, *z.shape))
    competitors *= (radius * rng.uniform(size=128)
                    / np.linalg.norm(competitors, axis=(1, 2)))[:, None, None]
    margin = min(objective(a, y, other, ridge) - objective(a, y, z, ridge) for other in competitors)
    check("active_solution_beats_feasible_challenges", margin >= -ABS_TOL, minimum_margin=margin)
    CASES["path_and_kkt"] = dict(alphas=alphas.tolist(), norms=norms, residuals=residuals,
                               radius=float(radius), multiplier=float(mu))

    a2, y2 = np.diag([2.0, 0.5]), np.array([[1.0], [2.0]])
    z2, mu2 = oracle(a2, y2, radius=0.4)
    angles = 2 * math.pi * np.arange(32768) / 32768
    circle = 0.4 * np.stack([np.cos(angles), np.sin(angles)], axis=1)
    grid_best = float(np.min(np.sum((circle @ a2.T - y2.T) ** 2, axis=1) / 2))
    best = objective(a2, y2, z2, 0.0)
    bounded("dense_circle_no_better_than_kkt", best, grid_best)
    bounded("dense_circle_approaches_kkt", grid_best - best, 3e-8)
    CASES["independent_circle_oracle"] = dict(points=32768, kkt=best, grid=grid_best,
                                             multiplier=mu2, update=z2.tolist())

    eps, noise = 2.0 ** -20, 2.0 ** -10
    ill_a, observed_y = np.diag([1.0, eps]), np.array([[0.0], [noise]])
    exact = np.array([[0.0], [noise / eps]])
    regularized = np.array([[0.0], [eps * noise / (eps ** 2 + eps)]])
    budgeted = np.array([[0.0], [0.125]])
    exact_residual = float(np.linalg.norm(ill_a @ exact - observed_y))
    close("ill_conditioned_exact_anchor_fit", exact_residual, 0.0)
    close("ill_conditioned_unseen_amplification", exact[1, 0], 1024.0)
    bounded("ridge_limits_ill_conditioned_parameter_noise",
            np.linalg.norm(regularized), np.linalg.norm(observed_y) / (2 * math.sqrt(eps)))
    close("bounded_ill_conditioned_kkt",
          ill_a.T @ (ill_a @ budgeted - observed_y)
          + (eps * noise / 0.125 - eps ** 2) * budgeted, np.zeros_like(budgeted))
    CASES["exact_anchor_instability_counterexample"] = dict(
        feature_singular_value=eps, target_noise=noise, pseudoinverse_norm=1024.0,
        pseudoinverse_anchor_error=exact_residual, ridge=eps,
        ridge_norm=float(np.linalg.norm(regularized)), radius=0.125,
        bounded_anchor_error=float(np.linalg.norm(ill_a @ budgeted - observed_y)),
        unseen_feature=[0.0, 1.0])

    h, target, weights = np.ones((2, 1)), np.array([[0.0], [1.0]]), np.array([100.0, 1.0])
    qa, qy = np.sqrt(weights)[:, None] * h, np.sqrt(weights)[:, None] * target
    weighted, _ = oracle(qa, qy)
    uniform, _ = oracle(h, target)
    close("quality_weighted_closed_solution", weighted, np.array([[1.0 / 101]]))
    check("quality_weighted_objective_improves",
          objective(qa, qy, weighted, 0) < objective(qa, qy, uniform, 0))
    check("low_weight_row_not_protected", abs(weighted[0, 0] - 1) > 0.9)
    check("weighted_fit_can_worsen_unweighted_objective",
          objective(h, target, weighted, 0) > objective(h, target, uniform, 0))
    scaled, _ = oracle(math.sqrt(7) * qa, math.sqrt(7) * qy, ridge=0.3)
    rescaled_ridge, _ = oracle(qa, qy, ridge=0.3 / 7)
    close("total_weight_scales_effective_ridge", scaled, rescaled_ridge)
    CASES["quality_weights"] = dict(weights=weights.tolist(), weighted=weighted.tolist(),
                                    uniform=uniform.tolist(), low_weight_error=float(1 - weighted[0, 0]))

    rank_a = np.array([[1., 0., 0.], [0., 0., 0.]])
    rank_y = np.array([[2., -2.], [3., -3.]])
    minimum, _ = oracle(rank_a, rank_y)
    alternative = minimum.copy()
    alternative[2] += np.array([0.2, -0.2])
    close("rank_deficient_same_fit", rank_a @ minimum, rank_a @ alternative)
    check("rank_deficient_nonunique_larger_norm", np.linalg.norm(alternative) > np.linalg.norm(minimum))
    zero, zero_mu = oracle(rank_a, rank_y, radius=0)
    close("zero_radius_returns_zero", zero, np.zeros_like(zero))
    check("zero_radius_has_no_regular_finite_multiplier",
          zero_mu is None and np.linalg.norm(rank_a.T @ rank_y) > 0)
    empty_info, _ = oracle(np.zeros((2, 3)), np.zeros((2, 2)), ridge=0.2)
    close("zero_information_minimum", empty_info, np.zeros_like(empty_info))
    CASES["rank_deficiency"] = dict(minimum_norm=float(np.linalg.norm(minimum)),
                                    alternative_norm=float(np.linalg.norm(alternative)),
                                    zero_radius_multiplier=None)

    fixed_a, fixed_y = rng.normal(size=(8, 4)), rng.normal(size=(8, 3))
    target_error = rng.normal(scale=0.3, size=fixed_y.shape)
    noise_records = []
    for bound in (None, 0.1, 0.7):
        first, first_mu = oracle(fixed_a, fixed_y, ridge=0.3, radius=bound)
        second, second_mu = oracle(fixed_a, fixed_y + target_error, ridge=0.3, radius=bound)
        difference = second - first
        distance = float(np.linalg.norm(difference))
        upper = float(np.linalg.norm(target_error) / (2 * math.sqrt(0.3)))
        bounded("fixed_design_noise_bound_" + str(bound), distance, upper)
        bounded("variational_noise_inequality_" + str(bound),
                np.linalg.norm(fixed_a @ difference) ** 2 + 0.3 * distance ** 2,
                float(np.sum(target_error * (fixed_a @ difference))))
        noise_records.append(dict(radius=bound, distance=distance, upper=upper,
                                  multipliers=[first_mu, second_mu]))
    tight, _ = oracle(np.array([[0.5]]), np.array([[1.0]]), ridge=0.25, radius=2.0)
    close("fixed_design_noise_constant_is_attained", np.linalg.norm(tight), 1.0)
    CASES["fixed_design_noise"] = noise_records

    posterior_records = []
    for index, (lam, rho) in enumerate(((0.08, None), (0.08, 0.25), (0.0, 0.3))):
        ah = (rng.normal(size=(6, 3)) if index < 2
              else np.array([[1., 0., 0.], [0., 0., 0.]]))
        yh = rng.normal(size=(ah.shape[0], 2))
        if index == 2:
            yh[0] = [2., -1.]
        feature_error = rng.normal(scale=0.01, size=ah.shape)
        prior_coefficient = rng.normal(size=(3, 2))
        target_noise = rng.normal(scale=0.012, size=yh.shape)
        at = ah + feature_error
        yt = yh + target_noise - feature_error @ prior_coefficient
        ea = float(np.linalg.norm(feature_error, ord=2))
        ey = float(np.linalg.norm(target_noise) + ea * np.linalg.norm(prior_coefficient))
        fitted, multiplier = oracle(ah, yh, ridge=lam, radius=rho)
        candidate = 0.97 * fitted + rng.normal(scale=0.001, size=fitted.shape)
        if rho is not None and np.linalg.norm(candidate) >= rho:
            candidate *= 0.98 * rho / np.linalg.norm(candidate)
        optimum, _ = oracle(at, yt, ridge=lam, radius=rho)
        observed_residual = ah @ candidate - yh
        true_residual = at @ candidate - yt
        grad_h = ah.T @ observed_residual + lam * candidate
        grad_t = at.T @ true_residual + lam * candidate
        nu = ea * np.linalg.norm(candidate) + ey
        dg = ea * np.linalg.norm(observed_residual) + (np.linalg.norm(ah, 2) + ea) * nu
        eta = float(np.linalg.norm(grad_h + multiplier * candidate) + dg)
        col_min = float(np.linalg.svd(ah, compute_uv=False)[-1]) if ah.shape[0] >= ah.shape[1] else 0.0
        curvature = lam + max(0.0, col_min - ea) ** 2
        slack = 0.0 if rho is None else multiplier * (rho ** 2 - np.linalg.norm(candidate) ** 2) / 2
        gap_upper = float(slack + eta ** 2 / (2 * (curvature + multiplier)))
        distance_curvature = curvature + multiplier / 2
        distance_upper = float((eta + math.sqrt(eta ** 2 + 4 * distance_curvature * slack))
                               / (2 * distance_curvature))
        gap = objective(at, yt, candidate, lam) - objective(at, yt, optimum, lam)
        distance = float(np.linalg.norm(candidate - optimum))
        suffix = str(index)
        bounded("correlated_right_hand_side_error_" + suffix, np.linalg.norm(yt - yh), ey)
        bounded("true_anchor_residual_" + suffix, np.linalg.norm(true_residual),
                np.linalg.norm(observed_residual) + nu)
        bounded("posterior_gradient_error_" + suffix, np.linalg.norm(grad_t - grad_h), dg)
        bounded("weyl_curvature_lower_bound_" + suffix, curvature,
                float(np.linalg.eigvalsh(at.T @ at + lam * np.eye(3))[0]))
        bounded("posterior_optimality_gap_" + suffix, gap, gap_upper)
        bounded("posterior_parameter_distance_" + suffix, distance, distance_upper)
        check("true_candidate_gap_nonnegative_" + suffix, gap >= -ABS_TOL, gap=gap)
        posterior_records.append(dict(ridge=lam, radius=rho, multiplier=multiplier,
            feature_error_bound=ea, target_error_bound=ey, gradient_error_bound=float(dg),
            eta=eta, curvature=curvature, complementarity_slack=float(slack),
            actual_gap=gap, gap_upper=gap_upper, actual_distance=distance,
            distance_upper=distance_upper))
    CASES["posterior_with_feature_and_target_error"] = posterior_records

    physical_h, physical_y = rng.normal(size=(6, 3)), rng.normal(size=(6, 2))
    metric_factor = rng.normal(size=(3, 3))
    metric = metric_factor.T @ metric_factor + 0.5 * np.eye(3)
    transform = np.array([[2., 0.4, 0.], [0., 0.25, 0.2], [0., 0., 3.]])
    changed_metric = transform.T @ metric @ transform
    unbounded, _ = oracle(physical_h, physical_y, ridge=0.27, metric=metric)
    metric_radius = 0.4 * metric_norm(unbounded, metric)
    physical, mu0 = oracle(physical_h, physical_y, ridge=0.27, radius=metric_radius, metric=metric)
    changed, mu1 = oracle(physical_h @ transform, physical_y, ridge=0.27,
                          radius=metric_radius, metric=changed_metric)
    close("general_coordinate_metric_update", physical, transform @ changed)
    close("general_coordinate_predictions", physical_h @ physical, physical_h @ transform @ changed)
    close("general_coordinate_multiplier", mu0, mu1)
    close("general_coordinate_norm", metric_norm(physical, metric), metric_norm(changed, changed_metric))
    naive, _ = oracle(physical_h @ transform, physical_y, ridge=0.27, radius=metric_radius)
    check("naive_euclidean_coordinate_change_differs", np.linalg.norm(transform @ naive - physical) > 1e-3)
    simple_h, simple_y, scaling = np.array([[1., 1.]]), np.array([[1.]]), np.diag([2., 1.])
    original, _ = oracle(simple_h, simple_y, ridge=1.)
    wrong, _ = oracle(simple_h @ scaling, simple_y, ridge=1.)
    correct, _ = oracle(simple_h @ scaling, simple_y, ridge=1., metric=scaling.T @ scaling)
    close("scaling_original_prediction_two_thirds", simple_h @ original, np.array([[2. / 3]]))
    close("scaling_naive_prediction_five_sixths", simple_h @ scaling @ wrong, np.array([[5. / 6]]))
    close("scaling_correct_metric_prediction", simple_h @ scaling @ correct, simple_h @ original)
    scaling10 = np.diag([10., 1.])
    naive_ball, _ = oracle(simple_h @ scaling10, simple_y, radius=0.5)
    correct_ball, _ = oracle(simple_h @ scaling10, simple_y, radius=0.5,
                            metric=scaling10.T @ scaling10)
    check("naive_coordinate_ball_breaks_physical_budget", np.linalg.norm(scaling10 @ naive_ball) > 0.9)
    close("transformed_metric_ball_preserves_physical_budget", np.linalg.norm(scaling10 @ correct_ball), 0.5)
    CASES["coordinate_metric"] = dict(correct_prediction_error=float(np.linalg.norm(
        physical_h @ physical - physical_h @ transform @ changed)),
        naive_ridge_prediction=float((simple_h @ scaling @ wrong)[0, 0]),
        correct_ridge_prediction=float((simple_h @ scaling @ correct)[0, 0]),
        naive_ball_physical_norm=float(np.linalg.norm(scaling10 @ naive_ball)),
        correct_ball_physical_norm=float(np.linalg.norm(scaling10 @ correct_ball)))

    unseen_a, unseen_x = np.array([[1., 0.]]), np.array([[0., 1.]])
    zero_fit = np.zeros((2, 1))
    unobserved_records = []
    for magnitude in (1., 10., 100.):
        truth = np.array([[0.], [magnitude]])
        close("unobserved_direction_anchor_fit_" + str(magnitude), unseen_a @ truth, unseen_a @ zero_fit)
        close("unobserved_direction_error_" + str(magnitude),
              np.linalg.norm(unseen_x @ (truth - zero_fit)), magnitude)
        unobserved_records.append(dict(anchor_error=0.0, unseen_error=magnitude,
                                       target_parameter_norm=magnitude))
    CASES["finite_anchor_no_unseen_guarantee"] = unobserved_records

    cover_a = rng.normal(size=(3, 5))
    truth = rng.normal(size=(5, 2))
    candidate = rng.normal(size=(5, 2))
    candidate *= 0.9 / np.linalg.norm(candidate)
    xi = rng.normal(scale=0.01, size=(3, 2))
    cover_y = cover_a @ truth + xi
    cover_residual = float(np.linalg.norm(cover_a @ candidate - cover_y))
    pinv = np.linalg.pinv(cover_a)
    projection = pinv @ cover_a
    cover_records = []
    for label, row in (("row_span", rng.normal(size=(1, 3)) @ cover_a),
                       ("outside_span", rng.normal(size=(1, 5)))):
        local_error = rng.normal(scale=0.01, size=(1, 2))
        error = float(np.linalg.norm(row @ candidate - row @ truth - local_error))
        upper = float(np.linalg.norm(row @ pinv) * (cover_residual + np.linalg.norm(xi))
                      + np.linalg.norm(row @ (np.eye(5) - projection)) * (0.9 + np.linalg.norm(truth))
                      + np.linalg.norm(local_error))
        bounded("deterministic_coverage_" + label, error, upper)
        cover_records.append(dict(case=label, actual=error, upper=upper))
    covariance = 1.4 * cover_a.T @ cover_a + 0.06 * np.eye(5)
    values, vectors = np.linalg.eigh(covariance)
    population = math.sqrt(5) * np.diag(np.sqrt(values)) @ vectors.T
    population_noise = rng.normal(scale=0.01, size=(5, 2))
    rms = float(np.sqrt(np.mean(np.sum((population @ (candidate - truth) - population_noise) ** 2, axis=1))))
    rms_upper = float(math.sqrt(1.4 * (cover_residual + np.linalg.norm(xi)) ** 2
                               + 0.06 * (0.9 + np.linalg.norm(truth)) ** 2)
                      + np.sqrt(np.mean(np.sum(population_noise ** 2, axis=1))))
    close("finite_population_covariance", population.T @ population / 5, covariance)
    bounded("population_coverage_conditional_bound", rms, rms_upper)
    CASES["conditional_coverage"] = dict(pointwise=cover_records, population_rms=rms,
                                        population_upper=rms_upper, covariance_condition="constructed equality")

    nominal = np.array([[1. / 3, -1. / 3]])
    stored = nominal.astype(np.float32).astype(np.float64)
    nominal_radius = float(np.linalg.norm(nominal))
    stored_radius = float(np.linalg.norm(stored))
    check("stored_rounding_can_exceed_radius", stored_radius > nominal_radius,
          nominal=nominal_radius, stored=stored_radius)
    storage_error = float(np.linalg.norm(stored - nominal))
    bounded("storage_norm_bound", stored_radius, nominal_radius + storage_error)
    storage_a = np.array([[1.], [2.]])
    bounded("storage_prediction_bound", np.linalg.norm(storage_a @ (stored - nominal)),
            np.linalg.norm(storage_a, 2) * storage_error)
    zero_radius_prior_error = float(np.linalg.norm(nominal.astype(np.float32).astype(np.float64) - nominal))
    check("zero_radius_cast_is_not_zero_update", zero_radius_prior_error > 0,
          actual_update_norm=zero_radius_prior_error)
    CASES["storage_rounding"] = dict(nominal_radius=nominal_radius, stored_radius=stored_radius,
        overshoot=stored_radius - nominal_radius, zero_radius_cast_error=zero_radius_prior_error,
        native_matmul_tested=False)

    common = np.array([[0.001, 0.001]])
    common_ridge = 0.2
    common_gap = common_ridge * np.linalg.norm(common) ** 2 / 2
    common_gradient = common_ridge * np.linalg.norm(common)
    wrong_bound = common_gradient ** 2 / (2 * (1 + common_ridge))
    correct_bound = common_gradient ** 2 / (2 * common_ridge)
    check("common_logit_invalid_data_curvature_counterexample", wrong_bound < common_gap / 2)
    close("common_logit_ridge_only_curvature_bound", common_gap, correct_bound)
    CASES["common_logit_curvature"] = dict(actual_gap=float(common_gap),
        invalid_full_column_curvature_bound=float(wrong_bound),
        correct_ridge_curvature_bound=float(correct_bound))

    result = dict(schema="hepta.stable-transport.independent-theory-checks.v1",
        seed=SEED, python=platform.python_version(), numpy=np.__version__,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        cases=CASES, checks=CHECKS, check_count=len(CHECKS),
        failed=[item["name"] for item in CHECKS if not item["passed"]],
        all_passed=all(item["passed"] for item in CHECKS),
        absolute_tolerance=ABS_TOL, root_solver_imported=False,
        uses_only_synthetic_small_matrices=True, interval_rounding_verified=False,
        wall_seconds=time.perf_counter() - started,
        limits="Conditional finite quadratic and coverage checks; no model, task-quality or NDU claim.")
    path = Path(__file__).with_name("independent_theory_checks_results.json")
    path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in ("check_count", "failed", "all_passed", "wall_seconds")}))
    if not result["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
