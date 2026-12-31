"""Exact stored-field checks and elementary certificates for the frozen residual."""
from fractions import Fraction
import math

import numpy as np


def outward(value, direction):
    rounded = float(value)
    if (direction < 0 and Fraction.from_float(rounded) > value) or (direction > 0 and Fraction.from_float(rounded) < value):
        rounded = math.nextafter(rounded, -math.inf if direction < 0 else math.inf)
    return rounded


def score(field, design):
    values = np.asarray(design, dtype=np.float64) @ np.asarray(field, dtype=np.float64).T
    return values[:, 1]-values[:, 0]


def materialize(prior, coefficients):
    if np.iscomplexobj(prior) or np.iscomplexobj(coefficients):
        raise ValueError("Real frozen parent and nonnegative coefficients required")
    old, a = np.asarray(prior), np.asarray(coefficients, dtype=np.float64)
    if (old.dtype != np.dtype("<f4") or old.shape != (2, 48) or not np.isfinite(old).all()
            or np.any(old[:, 24:]) or not np.array_equal(old[0], -old[1])
            or a.shape != (12,) or not np.isfinite(a).all() or np.any(a < 0)):
        raise ValueError("Frozen centered F32 parent and finite a>=0 required")
    with np.errstate(over="ignore", invalid="ignore"):
        half = np.asarray(a*.5, dtype="<f4")
    if not np.isfinite(half).all():
        raise ValueError("F32 posterior coefficients overflow")
    field = old.copy()
    field[0, 24::2], field[1, 24::2] = -half, half
    field[0, 25::2], field[1, 25::2] = half, -half
    if field[:, :24].tobytes() != old[:, :24].tobytes():
        raise AssertionError("Old F32 bytes were modified")
    field.flags.writeable = False
    return field


def certify(field, prior, design, signs, margins, rms, budget, epsilon):
    if any(np.iscomplexobj(x) for x in (field, prior, design, signs, margins, rms, budget)):
        raise ValueError("Complex inputs are not part of the real stored contract")
    if isinstance(budget, (bool, np.bool_)) or not math.isfinite(float(budget)) or float(budget) <= 0:
        raise ValueError("Positive finite real budget required")
    if not isinstance(epsilon, Fraction) or epsilon < 0:
        raise ValueError("Nonnegative exact saved posterior error required")
    w, old, h = np.asarray(field), np.asarray(prior), np.asarray(design, dtype=np.float64)
    s, mu, scales = np.asarray(signs), np.asarray(margins, dtype=np.float64), np.asarray(rms, dtype=np.float64)
    if (w.dtype != np.dtype("<f4") or old.dtype != np.dtype("<f4")
            or w.shape != (2, 48) or old.shape != w.shape or h.ndim != 2 or h.shape[1] != 48
            or s.shape != (len(h),) or not np.issubdtype(s.dtype, np.integer)
            or mu.shape != s.shape or scales.shape != (48,) or not len(h)):
        raise ValueError("Two stored F32 output rows and named 48-feature constraints required")
    if (not all(np.isfinite(x).all() for x in (w, old, h, mu, scales))
            or not np.isin(s, (-1, 1)).all() or np.any(mu <= 0) or np.any(scales <= 0)
            or np.max(abs(h)) > 1+2e-12 or np.any(old[:, 24:])):
        raise ValueError("Finite bounded features, positive margins and scales required")
    locked = w[:, :24].tobytes() == old[:, :24].tobytes()
    centered = np.array_equal(w[0], -w[1]) and np.array_equal(old[0], -old[1])
    antisymmetric = np.array_equal(w[:, 24::2], -w[:, 25::2])
    nonnegative = bool(np.all(w[1, 24::2] >= 0))
    f = Fraction.from_float
    weights = [[f(float(v)) for v in row] for row in w]
    parent = [[f(float(v)) for v in row] for row in old]
    margin_weights = [weights[1][j]-weights[0][j] for j in range(48)]
    actual_a = [margin_weights[24+2*j] for j in range(12)]
    metric = sum(f(float(scales[j]))*abs(margin_weights[j]-parent[1][j]+parent[0][j]) for j in range(48))
    factorized = sum((f(float(scales[24+2*j]))+f(float(scales[25+2*j])))*actual_a[j] for j in range(12))
    factor_pass = locked and centered and antisymmetric and nonnegative and metric == factorized
    gamma, tiny = Fraction(99, 2**53-99), Fraction(196, 2**1074)
    posterior_error = epsilon*sum(abs(x) for x in margin_weights[24:])
    observed = score(w, h)
    passed, enclosed, ideal, errors, lower, excess = [], [], [], [], [], []
    for i, row in enumerate(h):
        x = [f(float(v)) for v in row]
        exact = sum(x[j]*margin_weights[j] for j in range(48))
        magnitude = sum(abs(x[j]*weights[k][j]) for j in range(48) for k in (0, 1))
        error = gamma*magnitude+tiny
        signed_lower = int(s[i])*exact-error
        enclosed.append(math.isfinite(float(observed[i])) and abs(f(float(observed[i]))-exact) <= error)
        passed.append(signed_lower >= f(float(mu[i])))
        ideal.append(signed_lower-posterior_error >= f(float(mu[i])))
        errors.append(error)
        lower.append(signed_lower)
        excess.append(signed_lower-posterior_error-f(float(mu[i])))
    stored_pass = all(passed) and all(enclosed)
    budget_pass = metric <= f(float(budget))
    structure = bool(locked and centered and antisymmetric and nonnegative and factor_pass)
    return dict(old24_bytes_locked=locked, centered=centered, q_pairs_antisymmetric=antisymmetric,
        nonnegative_q_coefficients=nonnegative, exact_cost_factor_pass=factor_pass,
        effective_stored_coefficients=[str(a) for a in actual_a], cost_exact=str(metric),
        cost_factorized_exact=str(factorized), stored_cost_upper=outward(metric, 1),
        stored_budget=float(budget), stored_budget_pass=budget_pass, protected_rows=len(h),
        stored_margin_pass=stored_pass, stored_field_accepted=structure and stored_pass and budget_pass,
        ideal_q_margin_pass=all(ideal), combined_accepted=structure and stored_pass and budget_pass and all(ideal),
        minimum_stored_signed_margin_lower=outward(min(lower), -1),
        minimum_ideal_margin_excess_lower=outward(min(excess), -1),
        maximum_q_score_error_upper=outward(posterior_error, 1),
        maximum_readout_error_upper=outward(max(errors), 1),
        observed_readout_enclosed=all(enclosed),
        failed_margin_indices=[i for i, good in enumerate(passed) if not good],
        failed_ideal_margin_indices=[i for i, good in enumerate(ideal) if not good],
        scope="Only fixed stored TRAIN rows and the reused qualified ideal-q bound; old H/E remain stored rows. No unseen-data or full-core guarantee.")


def exact_problem(problem, joint):
    f = Fraction.from_float
    old = problem["prior"]
    w = [f(float(old[1, j]))-f(float(old[0, j])) for j in range(24)]
    a, rhs = [], []
    for index, sign, margin in zip(problem["indices"], problem["signs"], problem["margins"]):
        a.append([int(sign)*(f(float(joint[index, 2*j]))-f(float(joint[index, 2*j+1]))) for j in range(12)])
        p = sum(f(float(problem["h"][index, j]))*w[j] for j in range(24))
        rhs.append(f(float(margin))-int(sign)*p)
    costs = [f(float(problem["rms"][24+2*j]))+f(float(problem["rms"][25+2*j])) for j in range(12)]
    return a, rhs, costs


def dual_lower_bound(problem, joint, inequality_marginals):
    a, rhs, costs = exact_problem(problem, joint)
    values = np.asarray(inequality_marginals, dtype=np.float64)
    if values.shape != (354,) or not np.isfinite(values).all():
        raise ValueError("One saved finite LP marginal per original constraint required")
    lam = [Fraction.from_float(max(0., -float(v))) for v in values]
    projections = [sum(row[j]*v for row, v in zip(a, lam)) for j in range(12)]
    factor = max([Fraction(1)]+[value/c for value, c in zip(projections, costs)])
    scaled = [value/factor for value in lam]
    if not all(value/factor <= c for value, c in zip(projections, costs)):
        raise AssertionError("Nonnegative-variable dual feasibility failed")
    bound = sum(v*t for v, t in zip(scaled, rhs))
    return dict(normalization_exact=str(factor), lower_bound_exact=str(bound),
        lower_bound_down=outward(bound, -1), exact_dual_feasible=True,
        weak_margin_budget_four_infeasible_proved=bound > 4,
        scope="Restricted nonnegative residual, locked parent, stored q and unbuffered margins only.")


def one_row_farkas(problem, joint):
    """Optional zero-LP weak-margin obstruction; no extra certificate optimization."""
    a, rhs, _ = exact_problem(problem, joint)
    for k, (row, target) in enumerate(zip(a, rhs)):
        if target > 0 and all(value <= 0 for value in row):
            return dict(constraint_index=k, training_row_index=int(problem["indices"][k]),
                multiplier_exact="1", projections_exact=[str(v) for v in row],
                positive_rhs_exact=str(target), weak_margin_stored_problem_infeasible=True,
                scope="A nonnegative residual cannot reach this positive weak-margin rhs. Stored q only; not an ideal-q or unrestricted-model impossibility theorem.")
    return None
