"""Exact certificates for a finite, frozen, whole-policy calibration portfolio.

This is a verifier, not a neural optimizer or an estimator of unknown laws.
All coefficients are exact rationals. Scientific identity and uncertainty
assumptions must be established externally from the same complete endpoints.
"""

from dataclasses import asdict, dataclass
from fractions import Fraction as F
from hashlib import sha256
import json


def rational(value):
    if type(value) is int or isinstance(value, F):
        return F(value)
    raise TypeError("Use exact int/Fraction coefficients; no implicit float conversion")


def vector(values):
    return tuple(rational(value) for value in values)


def dot(left, right):
    if len(left) != len(right):
        raise ValueError("Vector dimensions differ")
    return sum((a * b for a, b in zip(left, right, strict=True)), F(0))


def matvec(matrix, value):
    return tuple(dot(row, value) for row in matrix)


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: wire(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(item) for item in value]
    return value


def require_psd(matrix):
    """Exact Schur-complement PSD test, including zero diagonal pivots."""
    size = len(matrix)
    if size == 0 or any(len(row) != size for row in matrix):
        raise ValueError("A nonempty square kernel is required")
    if any(matrix[i][j] != matrix[j][i] for i in range(size) for j in range(size)):
        raise ValueError("The kernel must be exactly symmetric")
    remaining = [list(row) for row in matrix]
    while remaining:
        diagonal = remaining[0][0]
        if diagonal < 0:
            raise ValueError("Kernel is not positive semidefinite")
        if diagonal == 0:
            if any(value != 0 for value in remaining[0][1:]):
                raise ValueError("Zero PSD diagonal has a nonzero off-diagonal")
            remaining = [row[1:] for row in remaining[1:]]
        else:
            remaining = [
                [
                    remaining[i][j] - remaining[i][0] * remaining[0][j] / diagonal
                    for j in range(1, len(remaining))
                ]
                for i in range(1, len(remaining))
            ]


def probability(value, size):
    value = vector(value)
    if len(value) != size or any(item < 0 for item in value) or sum(value) != 1:
        raise ValueError("A complete exact probability vector is required")
    return value


@dataclass(frozen=True)
class Problem:
    objective_id: str
    population_id: str
    policy_ids: tuple
    inverse_means: tuple
    output_laws: tuple
    target_law: tuple
    kernel: tuple
    calibration_cap: F
    constraint_rows: tuple
    constraint_bounds: tuple
    A: tuple
    b: tuple
    c: F

    @property
    def binding(self):
        raw = {
            "profile": "global-single-harmonic-before-root-coin",
            **wire(asdict(self)),
        }
        return sha256(
            json.dumps(
                raw, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode()
        ).hexdigest()


def make_problem(
    *,
    objective_id,
    population_id,
    policy_ids,
    inverse_means,
    output_laws,
    target_law,
    kernel,
    calibration_cap,
    constraint_rows=(),
    constraint_bounds=(),
):
    if not isinstance(objective_id, str) or not objective_id:
        raise ValueError("A declared objective identity is required")
    if not isinstance(population_id, str) or not population_id:
        raise ValueError("A declared input/target population identity is required")
    policies = tuple(policy_ids)
    if not policies or len(set(policies)) != len(policies):
        raise ValueError("Policies must be nonempty, complete and uniquely named")
    if any(not isinstance(item, str) or not item for item in policies):
        raise ValueError("Policy identities must be nonempty strings")
    means = vector(inverse_means)
    if len(means) != len(policies) or any(value <= 0 for value in means):
        raise ValueError("Every frozen law needs a positive finite inverse mean")
    target = probability(target_law, len(target_law))
    if not target:
        raise ValueError("Empty observable output support")
    laws = tuple(probability(law, len(target)) for law in output_laws)
    if len(laws) != len(policies):
        raise ValueError("Output laws and full policies have different populations")
    gram = tuple(vector(row) for row in kernel)
    if len(gram) != len(target):
        raise ValueError("Kernel support differs from complete output support")
    require_psd(gram)
    cap = rational(calibration_cap)
    if cap < 0:
        raise ValueError("MMD squared cap must be nonnegative")
    rows = tuple(vector(row) for row in constraint_rows)
    bounds = vector(constraint_bounds)
    if len(rows) != len(bounds) or any(len(row) != len(policies) for row in rows):
        raise ValueError("Affine constraint dimensions differ")
    A = tuple(tuple(dot(left, matvec(gram, right)) for right in laws) for left in laws)
    require_psd(A)
    b = tuple(dot(law, matvec(gram, target)) for law in laws)
    c = dot(target, matvec(gram, target))
    return Problem(
        objective_id,
        population_id,
        policies,
        means,
        laws,
        target,
        gram,
        cap,
        rows,
        bounds,
        A,
        b,
        c,
    )


def calibration(problem, weights):
    weights = probability(weights, len(problem.policy_ids))
    return (
        dot(weights, matvec(problem.A, weights))
        - 2 * dot(problem.b, weights)
        + problem.c
    )


def validate_problem(problem):
    if type(problem) is not Problem:
        raise TypeError("The exact declared Problem type is required")
    rebuilt = make_problem(
        objective_id=problem.objective_id,
        population_id=problem.population_id,
        policy_ids=problem.policy_ids,
        inverse_means=problem.inverse_means,
        output_laws=problem.output_laws,
        target_law=problem.target_law,
        kernel=problem.kernel,
        calibration_cap=problem.calibration_cap,
        constraint_rows=problem.constraint_rows,
        constraint_bounds=problem.constraint_bounds,
    )
    if rebuilt != problem:
        raise ValueError(
            "Derived coefficients do not belong to the bound probability laws"
        )


def slacks(problem, weights):
    weights = probability(weights, len(problem.policy_ids))
    return (
        problem.calibration_cap - calibration(problem, weights),
        *(
            bound - dot(row, weights)
            for row, bound in zip(
                problem.constraint_rows, problem.constraint_bounds, strict=True
            )
        ),
    )


def certify(problem, weights, *, calibration_multiplier, affine_multipliers=()):
    validate_problem(problem)
    weights = probability(weights, len(problem.policy_ids))
    lam = rational(calibration_multiplier)
    gamma = vector(affine_multipliers)
    if (
        lam < 0
        or len(gamma) != len(problem.constraint_rows)
        or any(value < 0 for value in gamma)
    ):
        raise ValueError("Dual multipliers must be nonnegative and dimension-complete")
    slack = slacks(problem, weights)
    if any(value < 0 for value in slack):
        raise ValueError(
            "A primal-infeasible point does not have an optimality certificate"
        )
    Aw = matvec(problem.A, weights)
    gradient = tuple(
        problem.inverse_means[index]
        + 2 * lam * (Aw[index] - problem.b[index])
        + sum(
            gamma[row] * problem.constraint_rows[row][index]
            for row in range(len(gamma))
        )
        for index in range(len(weights))
    )
    rho = dot(gradient, weights) - min(gradient)
    complementarity = lam * slack[0] + dot(gamma, slack[1:])
    objective = dot(problem.inverse_means, weights)
    lagrangian = objective - complementarity
    lower = lagrangian - rho
    gap = rho + complementarity
    assert rho >= 0 and gap == objective - lower
    positive_lower = max(lower, min(problem.inverse_means))
    assert 0 < positive_lower <= objective
    return {
        "schema": "hepta.finite-whole-policy-calibration.certificate.v1",
        "problem_binding": problem.binding,
        "objective_id": problem.objective_id,
        "population_id": problem.population_id,
        "weights": weights,
        "calibration_multiplier": lam,
        "affine_multipliers": gamma,
        "calibration": calibration(problem, weights),
        "constraint_slacks": slack,
        "lagrangian_gradient": gradient,
        "simplex_first_order_residual": rho,
        "complementarity_residual": complementarity,
        "lagrangian_at_candidate": lagrangian,
        "dual_lower_bound": lower,
        "positive_lower_bound": positive_lower,
        "candidate_inverse_value": objective,
        "inverse_gap_upper_from_residual": gap,
        "inverse_gap_upper_with_positive_bound": objective - positive_lower,
        "candidate_utility": 1 / objective,
        "optimal_utility_upper_bound": 1 / positive_lower,
        "utility_gap_upper": 1 / positive_lower - 1 / objective,
        "zero_residual_exact_global_optimum_in_declared_hull": gap == 0,
    }


def repair_to_baseline(problem, weights, baseline):
    validate_problem(problem)
    weights = probability(weights, len(problem.policy_ids))
    baseline = probability(baseline, len(problem.policy_ids))
    source_slacks = slacks(problem, weights)
    baseline_slacks = slacks(problem, baseline)
    if any(value < 0 for value in baseline_slacks):
        raise ValueError("A baseline must actually be feasible")
    fractions = [
        -current / (margin - current)
        for current, margin in zip(source_slacks, baseline_slacks, strict=True)
        if current < 0
    ]
    mixing = max(fractions, default=F(0))
    repaired = tuple(
        (1 - mixing) * old + mixing * reference
        for old, reference in zip(weights, baseline, strict=True)
    )
    assert 0 <= mixing <= 1 and all(value >= 0 for value in slacks(problem, repaired))
    change = dot(problem.inverse_means, repaired) - dot(problem.inverse_means, weights)
    bound = mixing * (max(problem.inverse_means) - min(problem.inverse_means))
    assert abs(change) <= bound
    return {
        "problem_binding": problem.binding,
        "original_weights": weights,
        "baseline": baseline,
        "mixing_fraction": mixing,
        "repaired_weights": repaired,
        "repaired_slacks": slacks(problem, repaired),
        "exact_inverse_objective_change": change,
        "absolute_inverse_objective_change_upper": bound,
        "minimal_mixing_fraction_claimed": False,
    }


def certify_under_uniform_errors(
    estimated_problem,
    weights,
    *,
    calibration_multiplier,
    affine_multipliers=(),
    inverse_mean_error,
    calibration_error,
    affine_errors=(),
):
    """Conditional certificate; the caller must independently prove error bounds."""
    validate_problem(estimated_problem)
    em, eh = rational(inverse_mean_error), rational(calibration_error)
    ec = vector(affine_errors)
    if (
        em < 0
        or eh < 0
        or len(ec) != len(estimated_problem.constraint_rows)
        or any(value < 0 for value in ec)
    ):
        raise ValueError("Uniform errors must be nonnegative and dimension-complete")
    candidate_slacks = slacks(estimated_problem, weights)
    if candidate_slacks[0] < eh or any(
        slack < error for slack, error in zip(candidate_slacks[1:], ec, strict=True)
    ):
        raise ValueError("Estimated constraint margins do not certify true feasibility")
    exact = certify(
        estimated_problem,
        weights,
        calibration_multiplier=calibration_multiplier,
        affine_multipliers=affine_multipliers,
    )
    penalty_error = exact["calibration_multiplier"] * eh + dot(
        exact["affine_multipliers"], ec
    )
    true_lower = exact["dual_lower_bound"] - em - penalty_error
    true_candidate_upper = exact["candidate_inverse_value"] + em
    gap = true_candidate_upper - true_lower
    assert gap == exact["inverse_gap_upper_from_residual"] + 2 * em + penalty_error
    positive_lower = max(true_lower, min(estimated_problem.inverse_means) - em)
    return {
        "schema": "hepta.finite-whole-policy-calibration.conditional-error-certificate.v1",
        "estimated_problem_binding": estimated_problem.binding,
        "point_certificate": exact,
        "uniform_inverse_mean_error": em,
        "uniform_calibration_error": eh,
        "uniform_affine_errors": ec,
        "true_feasibility_conditional_on_declared_uniform_bounds": True,
        "true_optimal_inverse_lower_bound": true_lower,
        "true_candidate_inverse_upper_bound": true_candidate_upper,
        "true_inverse_gap_upper": gap,
        "positive_inverse_lower_bound": positive_lower if positive_lower > 0 else None,
        "true_utility_gap_upper": (
            1 / positive_lower - 1 / true_candidate_upper
            if positive_lower > 0
            else None
        ),
        "data_or_population_bounds_proved_by_this_function": False,
        "neural_endpoint_or_probability_confidence_claim": False,
    }
