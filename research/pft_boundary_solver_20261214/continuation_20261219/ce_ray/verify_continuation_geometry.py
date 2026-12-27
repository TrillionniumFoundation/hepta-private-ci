"""Numerical checks of feasible continuation for fixed-head softmax CE.

The exact-arithmetic bounds assume x and the approximate projection are
feasible, eta > 0, and projection error is measured in
m(y) = g_hat.T @ (y-x) + ||y-x||_Q**2 / (2*eta).
This script prints JSON only. Its finite examples and floating-point tolerances
are numerical validation, not rigorous rounding enclosures or a general proof.
"""

import itertools
import json
import math

import numpy as np

from ce_ray import Ray, RayCell, RayObjective, minimize_ray


def check_upper(value, bound, label, tolerance=3e-11):
    if not math.isfinite(value) or not math.isfinite(bound):
        raise AssertionError(f"{label}: nonfinite comparison")
    if value > bound + tolerance * max(1.0, abs(value), abs(bound)):
        raise AssertionError(f"{label}: {value} exceeds {bound}")
    return max(0.0, value - bound)


class FullSoftmaxProblem:
    """Two full vocabulary columns, with only column zero editable."""

    def __init__(self, hidden, parent_logits, labels, quadratic):
        self.hidden = np.asarray(hidden, dtype=float)
        self.parent = np.asarray(parent_logits, dtype=float)
        self.labels = np.asarray(labels, dtype=int)
        self.q = np.asarray(quadratic, dtype=float)
        self.n = len(self.labels)
        self.gram = self.hidden.T @ self.hidden / self.n
        eigenvalues, eigenvectors = np.linalg.eigh(self.q)
        self.inverse_sqrt = (eigenvectors / np.sqrt(eigenvalues)) @ eigenvectors.T
        whitened = self.inverse_sqrt @ self.gram @ self.inverse_sqrt
        self.smoothness = 1.0 + 0.5 * float(np.linalg.eigvalsh(whitened)[-1])

    def evaluate(self, point):
        logits = self.parent.copy()
        logits[:, 0] += self.hidden @ point
        centered = logits - logits.max(axis=1, keepdims=True)
        log_probabilities = centered - np.log(
            np.exp(centered).sum(axis=1, keepdims=True)
        )
        probabilities = np.exp(log_probabilities)
        value = (-log_probabilities[np.arange(self.n), self.labels].mean()
                 + 0.5 * point @ self.q @ point)
        residual = probabilities[:, 0] - (self.labels == 0)
        gradient = self.hidden.T @ residual / self.n + self.q @ point
        weights = probabilities[:, 0] * probabilities[:, 1]
        hessian = self.q + (self.hidden.T * weights) @ self.hidden / self.n
        return float(value), gradient, hessian


class Triangle:
    def __init__(self, vertices):
        self.vertices = np.asarray(vertices, dtype=float)
        edges = np.roll(self.vertices, -1, axis=0) - self.vertices
        if edges[0, 0] * edges[1, 1] - edges[0, 1] * edges[1, 0] <= 0.0:
            raise ValueError("counterclockwise nondegenerate triangle required")
        self.a = np.column_stack((edges[:, 1], -edges[:, 0]))
        self.b = np.sum(self.a * self.vertices, axis=1)

    def feasible(self, point):
        return bool(np.all(self.a @ point <= self.b + 2e-12))

    def project_edges(self, target, q):
        """Minimize metric distance on each geometric boundary segment."""
        candidates = [target.copy()] if self.feasible(target) else []
        for index, start in enumerate(self.vertices):
            direction = self.vertices[(index + 1) % 3] - start
            alpha = np.clip(direction @ q @ (target - start)
                            / (direction @ q @ direction), 0.0, 1.0)
            candidates.append(start + alpha * direction)
        return min(candidates, key=lambda point:
                   float((point - target) @ q @ (point - target)))

    def project_active_sets(self, target, q):
        """Independently enumerate the free, one-face and two-face KKT systems."""
        candidates = []
        for size in range(3):
            for active in itertools.combinations(range(3), size):
                multipliers = np.zeros(3)
                if size:
                    a_active = self.a[list(active)]
                    kkt = np.block([[q, a_active.T],
                                    [a_active, np.zeros((size, size))]])
                    solution = np.linalg.solve(
                        kkt, np.concatenate((q @ target, self.b[list(active)]))
                    )
                    point = solution[:2]
                    multipliers[list(active)] = solution[2:]
                else:
                    point = target.copy()
                if self.feasible(point) and np.all(multipliers >= -2e-12):
                    distance = float((point - target) @ q @ (point - target))
                    candidates.append((distance, point, multipliers))
        if not candidates:
            raise AssertionError("no feasible active-set projection candidate")
        _, point, multipliers = min(candidates, key=lambda item: item[0])
        return point, multipliers


def dense_segment_minimum(problem, start, end):
    """An independent monotone derivative root using full softmax evaluations."""
    direction = end - start
    if float(problem.evaluate(start)[1] @ direction) >= 0.0:
        alpha = 0.0
    elif float(problem.evaluate(end)[1] @ direction) <= 0.0:
        alpha = 1.0
    else:
        lower, upper = 0.0, 1.0
        for _ in range(100):
            midpoint = 0.5 * (lower + upper)
            if midpoint == lower or midpoint == upper:
                break
            derivative = float(problem.evaluate(start + midpoint * direction)[1]
                               @ direction)
            if derivative < 0.0:
                lower = midpoint
            else:
                upper = midpoint
        alpha = 0.5 * (lower + upper)
    point = start + alpha * direction
    return alpha, problem.evaluate(point)[0], point


def global_triangle_oracle(problem, triangle):
    """Interior stationarity via Newton, plus every edge's monotone root."""
    newton = triangle.vertices.mean(axis=0)
    for _ in range(80):
        value, gradient, hessian = problem.evaluate(newton)
        if np.linalg.norm(gradient) <= 2e-13:
            break
        direction = np.linalg.solve(hessian, -gradient)
        step = 1.0
        for _ in range(60):
            candidate = newton + step * direction
            if problem.evaluate(candidate)[0] <= (
                    value + 1e-4 * step * float(gradient @ direction) + 1e-15):
                break
            step *= 0.5
        else:
            raise AssertionError("Newton line search failed")
        newton = candidate
    newton_residual = float(np.linalg.norm(problem.evaluate(newton)[1]))
    check_upper(newton_residual, 2e-12, "Newton stationarity", tolerance=1e-13)
    candidates = []
    if triangle.feasible(newton):
        candidates.append((problem.evaluate(newton)[0], newton, "interior"))
    for index, start in enumerate(triangle.vertices):
        _, value, point = dense_segment_minimum(
            problem, start, triangle.vertices[(index + 1) % 3]
        )
        candidates.append((value, point, f"edge_{index}"))
    value, point, location = min(candidates, key=lambda item: item[0])
    return point, value, {
        "point": point.tolist(), "value": value, "location": location,
        "newton_candidate": newton.tolist(),
        "newton_stationarity_norm": newton_residual,
        "candidate_values": {kind: val for val, _, kind in candidates},
    }


def frozen_segment_step(problem, start, end, inexact_line=False):
    """Use the frozen ray solver, checking it against dense full softmax."""
    direction = end - start
    protection = math.sqrt(2.0) * np.linalg.cholesky(
        problem.q - 0.2 * np.eye(2)
    ).T
    ray = Ray(direction[:, None], [0], base=start[:, None])
    cell = RayCell(ray, problem.hidden, problem.parent, problem.labels, protection)
    objective = RayObjective([cell], beta=1.0, ridge=0.2)
    solution = minimize_ray(objective, lower=0.0, upper=1.0,
                            x_tolerance=1e-13, gap_tolerance=1e-24,
                            max_iterations=100)
    dense_error = 0.0
    for alpha in [0.0, 0.37, 1.0, solution.alpha]:
        value, gradient, hessian = problem.evaluate(start + alpha * direction)
        dense = np.array([value, gradient @ direction, direction @ hessian @ direction])
        evaluated = objective.evaluate(alpha)
        actual = np.array([evaluated.value, evaluated.derivative, evaluated.curvature])
        np.testing.assert_allclose(actual, dense, rtol=5e-12, atol=2e-12)
        dense_error = max(dense_error, float(np.max(np.abs(actual - dense))))
    _, minimum, _ = dense_segment_minimum(problem, start, end)
    check_upper(problem.evaluate(start + solution.alpha * direction)[0] - minimum,
                solution.gap_upper_diagnostic, "frozen ray gap")
    alpha = 0.9 * solution.alpha if inexact_line else solution.alpha
    point = start + alpha * direction
    value = problem.evaluate(point)[0]
    delta = max(0.0, value - minimum)
    if not inexact_line:
        delta = max(delta, solution.gap_upper_diagnostic)
    return point, value, delta, dense_error, float(alpha)


def quadratic_model(point, start, gradient, q, eta):
    displacement = point - start
    return float(gradient @ displacement + displacement @ q @ displacement / (2.0 * eta))


def approximate_projection(triangle, exact, start, gradient, q, eta, budget):
    if budget == 0.0:
        return exact.copy(), 0.0
    minimum = quadratic_model(exact, start, gradient, q, eta)
    vertex = max(triangle.vertices, key=lambda point:
                 quadratic_model(point, start, gradient, q, eta))
    lower, upper = 0.0, 1.0
    for _ in range(70):
        midpoint = 0.5 * (lower + upper)
        point = exact + midpoint * (vertex - exact)
        gap = quadratic_model(point, start, gradient, q, eta) - minimum
        if gap <= budget:
            lower = midpoint
        else:
            upper = midpoint
    point = exact + lower * (vertex - exact)
    epsilon = max(0.0, quadratic_model(point, start, gradient, q, eta) - minimum)
    check_upper(epsilon, budget, "approximate projection budget")
    if not triangle.feasible(point):
        raise AssertionError("approximate projection is infeasible")
    return point, epsilon


def continuation_run(name, problem, triangle, optimum, minimum, eta,
                     projection_budget=0.0, error_scale=0.0,
                     inexact_line=False, steps=24):
    permitted = 1.0 / ((2.0 if error_scale else 1.0) * problem.smoothness)
    check_upper(eta, permitted, "step-size premise", tolerance=1e-14)
    point = triangle.vertices[0].copy()
    initial_gap = problem.evaluate(point)[0] - minimum
    rate = 1.0 - eta / (2.0 if error_scale else 1.0)
    envelope = initial_gap
    gaps, envelopes = [initial_gap], [initial_gap]
    maxima = {key: 0.0 for key in (
        "recurrence_violation", "envelope_violation", "objective_increase",
        "projection_model_gap", "line_delta", "dual_error_norm",
        "ray_dense_disagreement", "young_descent_violation",
        "young_comparison_violation", "projection_comparison_violation",
        "projection_point_disagreement", "endpoint_distance")}
    for iteration in range(steps):
        value, gradient, _ = problem.evaluate(point)
        gap = max(0.0, value - minimum)
        if not error_scale and not projection_budget and gap < 2e-14:
            break
        unit = np.array([math.cos(iteration + 0.3), math.sin(iteration + 0.3)])
        error = error_scale * (np.linalg.cholesky(problem.q) @ unit)
        xi_squared = max(0.0, float(error @ np.linalg.solve(problem.q, error)))
        estimated = gradient + error
        target = point - eta * np.linalg.solve(problem.q, estimated)
        exact = triangle.project_edges(target, problem.q)
        independent, _ = triangle.project_active_sets(target, problem.q)
        disagreement = float(np.linalg.norm(exact - independent))
        check_upper(disagreement, 0.0, "projection oracle agreement")
        maxima["projection_point_disagreement"] = max(
            maxima["projection_point_disagreement"], disagreement)
        projected, epsilon = approximate_projection(
            triangle, exact, point, estimated, problem.q, eta, projection_budget)
        model = quadratic_model(projected, point, estimated, problem.q, eta)
        fraction = eta / (2.0 if error_scale else 1.0)
        comparator = point + fraction * (optimum - point)
        comparator_model = quadratic_model(comparator, point, estimated, problem.q, eta)
        maxima["projection_comparison_violation"] = max(
            maxima["projection_comparison_violation"],
            check_upper(model, comparator_model + epsilon, "model comparison"))
        if error_scale:
            maxima["young_descent_violation"] = max(
                maxima["young_descent_violation"], check_upper(
                    problem.evaluate(projected)[0] - value - model,
                    eta * xi_squared, "first Young inequality"))
            maxima["young_comparison_violation"] = max(
                maxima["young_comparison_violation"], check_upper(
                    comparator_model + 0.5 * eta * gap,
                    0.5 * eta * xi_squared, "second Young inequality"))
        else:
            check_upper(comparator_model, -eta * gap, "strong-convexity comparison")
        new_point, new_value, delta, dense_error, alpha = frozen_segment_step(
            problem, point, projected, inexact_line)
        if not triangle.feasible(new_point):
            raise AssertionError("ray step is infeasible")
        new_gap = max(0.0, new_value - minimum)
        noise = 1.5 * eta * xi_squared if error_scale else 0.0
        bound = rate * gap + epsilon + delta + noise
        envelope = rate * envelope + epsilon + delta + noise
        maxima["recurrence_violation"] = max(maxima["recurrence_violation"],
            check_upper(new_gap, bound, "one-step contraction"))
        maxima["envelope_violation"] = max(maxima["envelope_violation"],
            check_upper(new_gap, envelope, "unrolled contraction"))
        maxima["objective_increase"] = max(maxima["objective_increase"], new_value - value)
        maxima["projection_model_gap"] = max(maxima["projection_model_gap"], epsilon)
        maxima["line_delta"] = max(maxima["line_delta"], delta)
        maxima["dual_error_norm"] = max(maxima["dual_error_norm"], math.sqrt(xi_squared))
        maxima["ray_dense_disagreement"] = max(maxima["ray_dense_disagreement"], dense_error)
        if not error_scale and not projection_budget and not inexact_line:
            displacement = projected - point
            check_upper(float(gradient @ displacement),
                        -float(displacement @ problem.q @ displacement) / eta,
                        "projected descent")
            distance = float(np.linalg.norm(new_point - projected))
            check_upper(distance, 0.0, "safe exact projection uses the segment endpoint")
            check_upper(new_value, value, "exact continuation descent")
            maxima["endpoint_distance"] = max(maxima["endpoint_distance"], distance)
        point = new_point
        gaps.append(new_gap)
        envelopes.append(envelope)
    return {"name": name, "eta": eta, "contraction_factor": rate,
            "iterations": len(gaps) - 1, "initial_gap": initial_gap,
            "final_gap": gaps[-1], "final_point": point.tolist(),
            "gap_path": gaps, "bound_path": envelopes, "maxima": maxima}


def verify_stagnation():
    problem = FullSoftmaxProblem(np.eye(2), [[1.0, 0.0], [0.0, 0.0]],
                                 [1, 0], np.eye(2))
    start = np.zeros(2)
    initial, gradient, _ = problem.evaluate(start)
    expected = np.array([0.5 / (1.0 + math.exp(-1.0)), -0.25])
    np.testing.assert_allclose(gradient, expected, atol=1e-15, rtol=1e-15)
    raw = -gradient
    keep_normal = np.array([-1.0, 0.0])
    raw_alpha_max = float(-keep_normal @ start / (keep_normal @ raw))
    if raw_alpha_max != 0.0:
        raise AssertionError("the raw negative-gradient ray must be blocked")
    projected = np.array([max(0.0, raw[0]), raw[1]])
    np.testing.assert_allclose(projected, [0.0, 0.25], atol=1e-15, rtol=1e-15)
    check_upper(float(gradient @ projected), -float(projected @ projected),
                "halfspace projected descent")
    lower, upper = 0.0, 0.5
    for _ in range(100):
        midpoint = 0.5 * (lower + upper)
        if midpoint - 0.5 / (1.0 + math.exp(midpoint)) < 0.0:
            lower = midpoint
        else:
            upper = midpoint
    root = 0.5 * (lower + upper)
    optimum = np.array([0.0, root])
    minimum = problem.evaluate(optimum)[0]
    point, value, delta, disagreement, alpha = frozen_segment_step(
        problem, start, projected)
    np.testing.assert_allclose(point, optimum, atol=5e-11, rtol=5e-11)
    check_upper(value - minimum, delta, "halfspace global optimum")
    eta = 1.0
    probe_alpha = min(1.0, 1.0 / (eta * problem.smoothness))
    rate = 1.0 - probe_alpha * min(eta, 1.0)
    model = quadratic_model(projected, start, gradient, problem.q, eta)
    check_upper(model, -min(eta, 1.0) * (initial - minimum),
                "arbitrary-step model contraction")
    check_upper(problem.evaluate(start + probe_alpha * projected)[0],
                initial + probe_alpha * model, "arbitrary-step smoothness probe")
    check_upper(value - minimum, rate * (initial - minimum) + delta,
                "arbitrary-step ray contraction")
    if not eta > 1.0 / problem.smoothness or not 0.0 < alpha < 1.0:
        raise AssertionError("the arbitrary-step example must use an interior ray root")
    if initial - value <= 1e-3:
        raise AssertionError("projected continuation must improve true softmax CE")
    return {
        "initial_gradient": gradient.tolist(), "raw_alpha_max": raw_alpha_max,
        "projected_direction": projected.tolist(), "projection_eta": 1.0,
        "line_alpha": alpha, "point": point.tolist(), "analytic_root": root,
        "initial_value": initial, "optimal_value": minimum,
        "improvement": initial - value, "line_delta": delta,
        "ray_dense_disagreement": disagreement,
        "arbitrary_step_bound": {"smoothness_upper": problem.smoothness,
                                 "probe_alpha": probe_alpha, "contraction_factor": rate,
                                 "next_gap_bound": rate * (initial - minimum) + delta,
                                 "actual_next_gap": max(0.0, value - minimum)},
    }


def verify_all():
    hidden = np.array([[1.7, 0.2], [1.2, -0.3], [0.8, 0.4],
                       [1.5, 0.9], [0.2, 1.6], [-0.4, 0.9]])
    bias = np.array([-0.4, 0.2, -0.2, 0.3, -0.6, 0.1])
    problem = FullSoftmaxProblem(
        hidden, np.column_stack((bias, np.zeros(6))), np.zeros(6, dtype=int),
        np.array([[1.0, 0.15], [0.15, 0.7]]))
    triangle = Triangle([[-0.25, -0.15], [0.45, -0.2], [0.15, 0.35]])
    optimum, minimum, oracle = global_triangle_oracle(problem, triangle)
    gradient = problem.evaluate(optimum)[1]
    fixed = triangle.project_edges(optimum - np.linalg.solve(problem.q, gradient), problem.q)
    fixed_residual = float(np.linalg.norm(fixed - optimum))
    check_upper(fixed_residual, 0.0, "optimal projected-gradient fixed point")
    oracle["projected_fixed_point_residual"] = fixed_residual
    oracle["gradient_norm"] = float(np.linalg.norm(gradient))
    oracle["active_constraints"] = np.flatnonzero(
        np.abs(triangle.a @ optimum - triangle.b) <= 1e-10).tolist()
    max_disagreement = max_kkt = max_complementarity = 0.0
    eigenvalue_min, eigenvalue_max = math.inf, -math.inf
    count = 0
    for coordinates in itertools.product(np.linspace(-1.2, 1.2, 9),
                                         np.linspace(-0.9, 0.9, 9)):
        target = np.array(coordinates)
        geometric = triangle.project_edges(target, problem.q)
        active, multipliers = triangle.project_active_sets(target, problem.q)
        disagreement = float(np.linalg.norm(geometric - active))
        check_upper(disagreement, 0.0, "grid projection agreement")
        stationarity = problem.q @ (active - target) + triangle.a.T @ multipliers
        kkt = float(np.linalg.norm(stationarity))
        complementarity = abs(float(multipliers @ (triangle.b - triangle.a @ active)))
        check_upper(kkt, 0.0, "projection KKT stationarity")
        check_upper(complementarity, 0.0, "projection KKT complementarity")
        max_disagreement = max(max_disagreement, disagreement)
        max_kkt, max_complementarity = max(max_kkt, kkt), max(max_complementarity, complementarity)
        whitened = problem.inverse_sqrt @ problem.evaluate(target)[2] @ problem.inverse_sqrt
        eigenvalues = np.linalg.eigvalsh(whitened)
        check_upper(1.0, float(eigenvalues[0]), "metric strong convexity")
        check_upper(float(eigenvalues[-1]), problem.smoothness, "metric smoothness")
        eigenvalue_min = min(eigenvalue_min, float(eigenvalues[0]))
        eigenvalue_max = max(eigenvalue_max, float(eigenvalues[-1]))
        count += 1
    runs = [
        continuation_run("exact_at_maximum_safe_eta", problem, triangle, optimum,
                         minimum, 1.0 / problem.smoothness),
        continuation_run("exact_at_half_safe_eta", problem, triangle, optimum,
                         minimum, 0.5 / problem.smoothness),
        continuation_run("approximate_projection_and_line", problem, triangle, optimum,
                         minimum, 0.7 / problem.smoothness,
                         projection_budget=2e-5, inexact_line=True),
        continuation_run("gradient_error_projection_and_line", problem, triangle, optimum,
                         minimum, 0.5 / problem.smoothness,
                         projection_budget=3e-6, error_scale=0.04, inexact_line=True),
    ]
    for run in runs[2:]:
        if run["maxima"]["projection_model_gap"] <= 0.0 or run["maxima"]["line_delta"] <= 0.0:
            raise AssertionError("the inexact cases must exercise positive error terms")
    return {
        "status": "ok",
        "numerical_semantics": "floating-point validation of finite examples; no rounding enclosure",
        "projection_error_units": "gap of g_hat dot (p-x) + ||p-x||_Q^2/(2 eta)",
        "metric": {"q": problem.q.tolist(), "gram": problem.gram.tolist(),
                   "smoothness_upper": problem.smoothness,
                   "sampled_hessian_eigenvalue_min": eigenvalue_min,
                   "sampled_hessian_eigenvalue_max": eigenvalue_max},
        "projection_checks": {"cases": count, "max_point_disagreement": max_disagreement,
                              "max_kkt_residual": max_kkt,
                              "max_complementarity_residual": max_complementarity},
        "global_oracle": oracle, "stagnation_example": verify_stagnation(),
        "continuation_runs": runs,
    }


if __name__ == "__main__":
    print(json.dumps(verify_all(), indent=2, sort_keys=True, allow_nan=False))
