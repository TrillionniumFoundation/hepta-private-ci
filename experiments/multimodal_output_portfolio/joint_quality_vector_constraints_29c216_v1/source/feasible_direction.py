"""Exact small Gram QP and Farkas evidence; no model, optimizer dispatch or I/O.

K is the Gram matrix of [g, a_1, ..., a_k] in the fixed M^{-1} metric.
The caller must bind the actual full joint gradients and metric to K.
The returned coefficients lift to d=M^{-1}(g + sum_i lambda_i a_i).
No coordinate clipping, utility update, masking choice or numerical run occurs
on import. This is a general linear-constraint QP, not the older budget QP.
"""
from fractions import Fraction
from itertools import combinations
from bounded_rational import (
    MAX_CONSTRAINTS, MAX_FACES, Trace, Work, matrix, vector,
    require_psd, solve_nonsingular,
)


def _problem(gram, rhs, labels, work):
    if type(labels) is not tuple or not 4 <= len(labels) <= MAX_CONSTRAINTS:
        raise ValueError("Four modal constraints and at most four additional rows")
    if labels[:4] != ("H_T", "H_I", "H_A", "H_V") or len(set(labels)) != len(labels):
        raise ValueError("Explicit ordered four-quality rows; unique additional labels")
    if any(type(s) is not str or not 1 <= len(s) <= 48 for s in labels):
        raise ValueError("Bounded row labels")
    b = vector(rhs, len(labels))
    k = matrix(gram, len(labels) + 1)
    require_psd(k, work)
    return k, b


def _face(k, b, active, work):
    n = len(b)
    q = k[0][1:]
    g = tuple(row[1:] for row in k[1:])
    if active:
        sub = tuple(tuple(g[i][j] for j in active) for i in active)
        rhs = tuple(work.sub(b[i], q[i]) for i in active)
        solved = solve_nonsingular(sub, rhs, work)
        if solved is None:
            return {"active": active, "status": "SINGULAR_FACE", "accepted": False}
    else:
        solved = ()
    lam = [Fraction(0)] * n
    for i, value in zip(active, solved):
        lam[i] = value
    lam = tuple(lam)
    gl = tuple(work.dot(row, lam) for row in g)
    ad = tuple(work.add(qi, gi) for qi, gi in zip(q, gl))
    gd = work.add(k[0][0], work.dot(q, lam))
    norm = work.add(work.add(k[0][0], work.mul(Fraction(2), work.dot(q, lam))),
                    work.dot(lam, gl))
    slacks = tuple(work.sub(x, y) for x, y in zip(ad, b))
    complementarity = tuple(work.mul(x, y) for x, y in zip(lam, slacks))
    conditions = {
        "nonnegative_multipliers": all(x >= 0 for x in lam),
        "all_linear_constraints": all(x >= 0 for x in slacks),
        "complementarity": all(x == 0 for x in complementarity),
        "nonnegative_metric_norm": norm >= 0,
    }
    accepted = all(conditions.values())
    return {
        "active": active, "status": "KKT" if accepted else "REJECTED_FACE",
        "multipliers": lam, "a_dot_d": ad, "g_dot_d": gd,
        "metric_norm_squared": norm, "linear_slacks": slacks,
        "complementarity": complementarity, "conditions": conditions,
        "primal_objective": work.sub(work.div(norm, Fraction(2)), gd),
        "accepted": accepted,
    }


def solve_gram(gram, rhs, labels, *, retain):
    """At most 256 faces. A resource/bit rejection is never infeasibility."""
    trace = Trace(retain)
    trace.emit("quality_vector.gram.request", {
        "gram": gram, "rhs": rhs, "labels": labels,
        "meaning": "conditional exact gradient Gram data, not a model gradient claim",
    })
    work = Work()
    try:
        k, b = _problem(gram, rhs, labels, work)
        trace.emit("quality_vector.gram.domain", {
            "exact_psd": True, "constraints": len(b), "max_faces": MAX_FACES,
            "external_gradient_and_metric_binding_required": True,
        })
        tested = 0
        accepted = None
        for size in range(len(b) + 1):
            for active in combinations(range(len(b)), size):
                tested += 1
                if tested > MAX_FACES:
                    raise ValueError("Declared active-face limit")
                result = _face(k, b, active, work)
                trace.emit("quality_vector.gram.face", result)
                if result["accepted"]:
                    accepted = result
                    break
            if accepted is not None:
                break
        if accepted is None:
            result = {
                "status": "HOLD_NO_KKT_FACE", "tested_faces": tested,
                "arithmetic_operations": work.operations,
                "nonlinear_or_other_stratum_infeasibility_claimed": False,
                "separate_farkas_witness_required_for_reported_linear_infeasibility": True,
            }
        else:
            zero_rhs = all(x == 0 for x in b)
            if zero_rhs and accepted["g_dot_d"] != accepted["metric_norm_squared"]:
                raise ArithmeticError("Exact tangent-cone energy identity")
            result = {
                "status": ("FIRST_ORDER_STATIONARY_ON_THIS_CONE"
                           if zero_rhs and accepted["metric_norm_squared"] == 0
                           else "KKT_DIRECTION"),
                "tested_faces": tested, "arithmetic_operations": work.operations,
                "labels": labels, "face": accepted,
                "lift_coefficients": (Fraction(1),) + accepted["multipliers"],
                "lift_rule": "M_inverse applied to g plus weighted quality/resource gradients",
                "zero_rhs": zero_rhs,
                "strict_objective_slope": accepted["g_dot_d"] > 0,
                "actual_joint_gradient_binding_verified_here": False,
                "step_or_hard_quality_acceptance_claimed": False,
            }
        trace.emit("quality_vector.gram.return", result)
        return result
    except Exception as exc:
        trace.emit("quality_vector.gram.failure", {
            "type": type(exc).__name__, "message": str(exc),
            "arithmetic_operations": work.operations,
            "infeasibility_claimed": False,
        })
        raise


def verify_farkas(gram, rhs, labels, witness, *, retain):
    """z>=0, z^T G z=0 and z^T b>0 imply no Ad>=b."""
    trace = Trace(retain)
    trace.emit("quality_vector.farkas.request", {
        "gram": gram, "rhs": rhs, "labels": labels, "witness": witness,
    })
    work = Work()
    try:
        k, b = _problem(gram, rhs, labels, work)
        z = vector(witness, len(b))
        if any(x < 0 for x in z):
            raise ValueError("Farkas multipliers must be nonnegative")
        g = tuple(row[1:] for row in k[1:])
        norm = work.dot(z, tuple(work.dot(row, z) for row in g))
        contradiction = work.dot(z, b)
        accepted = norm == 0 and contradiction > 0
        result = {
            "accepted": accepted, "weighted_normal_metric_norm_squared": norm,
            "positive_rhs_contradiction": contradiction,
            "scope": "only the supplied exact linearized system and fixed metric",
            "actual_gradient_binding_verified_here": False,
            "arithmetic_operations": work.operations,
        }
        trace.emit("quality_vector.farkas.return", result)
        return result
    except Exception as exc:
        trace.emit("quality_vector.farkas.failure", {
            "type": type(exc).__name__, "message": str(exc),
            "arithmetic_operations": work.operations,
        })
        raise
