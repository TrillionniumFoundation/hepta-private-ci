"""Exact-rational PRICE-to-ACT bounds; no model, fitting, or backend assumptions."""
from fractions import Fraction


def exact(value, name="value", *, nonnegative=False):
    if type(value) not in (int, Fraction):
        raise TypeError(name + " must be an exact int or Fraction")
    value = Fraction(value)
    if nonnegative and value < 0:
        raise ValueError(name + " must be nonnegative")
    return value


def logit_oscillation(before, after):
    if len(before) != 7 or len(after) != 7:
        raise ValueError("exactly seven legal, fixed options are required")
    d = [exact(b, "after") - exact(a, "before") for a, b in zip(before, after)]
    return max(d) - min(d)


def confidence_bounds(omega):
    """Top1, top1-top2, normalized clamped entropy, and fixed option count."""
    omega = exact(omega, "omega", nonnegative=True)
    return (min(Fraction(1), omega / 4), min(Fraction(1), omega / 2),
            min(Fraction(1), 21 * omega / 2), Fraction(0))


def rankone_act_coefficients(confidence_columns, base_rows, a, b):
    """ACT0[:,768:771], base (2,256), A (64), B (2): exact-real coefficients.

    Caller binds frozen inputs/factors/biases. Do not substitute a rounded
    effective matrix for the real meaning of the unmerged rank-one factors.
    """
    if (len(confidence_columns) != 256 or any(len(row) != 3 for row in confidence_columns)
            or len(base_rows) != 2 or any(len(row) != 256 for row in base_rows)
            or len(a) != 64 or len(b) != 2):
        raise ValueError("fixed ACT0/ACT2/rank-one source shapes required")
    a = [exact(x, "A") for x in a]
    beta = exact(b[0], "B0") - exact(b[1], "B1")
    result = [Fraction(0) for _ in range(3)]
    for i in range(256):
        v = exact(base_rows[0][i], "base0") - exact(base_rows[1][i], "base1")
        if i < 64:
            v += beta * a[i]
        for j in range(3):
            result[j] += abs(v * exact(confidence_columns[i][j], "ACT0 coefficient"))
    return tuple(result)


def margin_bound(coefficients, omega):
    if len(coefficients) != 3:
        raise ValueError("three confidence coefficients required")
    c = [exact(x, "coefficient", nonnegative=True) for x in coefficients]
    b = confidence_bounds(omega)
    return Fraction(5, 4) * sum((c[j] * b[j] for j in range(3)), Fraction(0))


def machine_margin_condition(observed_margin, coefficients, omega, *,
                             parent_error=None, candidate_error=None):
    """Conditional claim only; supplied error numbers do not establish their provenance."""
    margin = exact(observed_margin, "observed_margin")
    delta = margin_bound(coefficients, omega)
    answer = {"real_margin_change_upper": delta,
              "machine_stability_established": False,
              "conditional_strict_winner_preserved": None,
              "external_dispatch_authority": False,
              "backend_error_contract_established_by_this_function": False}
    if parent_error is None or candidate_error is None:
        answer["status"] = "missing_separately_justified_backend_error_bounds"
        return answer
    e0 = exact(parent_error, "parent_error", nonnegative=True)
    e1 = exact(candidate_error, "candidate_error", nonnegative=True)
    answer.update(status="conditional_on_supplied_backend_error_contract",
                  total_margin_change_upper=delta + e0 + e1,
                  conditional_strict_winner_preserved=abs(margin) > delta + e0 + e1)
    return answer
