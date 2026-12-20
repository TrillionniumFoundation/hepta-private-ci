"""Exact TV dual certificates and derivatives on a strict transfer face."""

from dataclasses import dataclass
from fractions import Fraction

from full_alphabet_tv import rational


@dataclass(frozen=True)
class Certificate:
    value: Fraction
    q: tuple
    nu: Fraction
    r: tuple
    lam: Fraction
    threshold: Fraction
    strict_transfer_face: bool


def upper_certificate(row, values):
    """Certify max q.v on a fixed allowed alphabet, including nominal zeros.

    Enumerating value thresholds is independent of the reference operator's
    sorted mass-transfer loop. The selected certificate need not be a gradient
    at a tie, a TV-budget breakpoint, or a simplex boundary.
    """
    v = tuple(rational(x) for x in values)
    p, allowed, delta = row.nominal, row.allowed, row.radius
    if len(v) != len(p):
        raise ValueError("The value vector must use the complete state dictionary")
    top = max(v[i] for i in allowed)
    thresholds = sorted({v[i] for i in allowed})
    candidates = [(sum(p[i] * max(v[i], tau) for i in allowed)
                   + delta * (top - tau), tau) for tau in thresholds]
    value, tau = min(candidates)
    lam, nu = (top - tau) / 2, (top + tau) / 2
    r = tuple(max(v[i], tau) - nu if i in allowed else rational(0)
              for i in range(len(p)))
    target = max(i for i in allowed if v[i] == top)
    transferred = min(delta, sum(p[i] for i in allowed if v[i] < top))
    low = tuple(i for i in allowed if v[i] < tau)
    remaining = transferred - sum(p[i] for i in low)
    q = list(p)
    for i in low:
        q[i] = rational(0)
    for i in allowed:
        if v[i] == tau and i != target:
            removed = min(remaining, p[i])
            q[i] -= removed
            remaining -= removed
    q[target] += transferred
    lower_mass = sum(p[i] for i in low)
    threshold_mass = sum(p[i] for i in allowed if v[i] == tau)
    strict = (all(p[i] > 0 for i in allowed) and len(thresholds) == len(allowed)
              and lower_mass < delta < lower_mass + threshold_mass and tau < top)
    if remaining != 0 or min(q) < 0 or sum(q) != 1:
        raise ArithmeticError("Threshold certificate failed primal feasibility")
    if sum(abs(a - b) for a, b in zip(q, p)) > 2 * delta:
        raise ArithmeticError("Threshold certificate exceeded the TV radius")
    if value != sum(a * b for a, b in zip(q, v)):
        raise ArithmeticError("Threshold primal and dual values disagree")
    return Certificate(value, tuple(q), nu, r, lam, tau, strict)


def strict_gradient(row, values, objective):
    """Return ordinary derivatives only on the documented open active face.

    Logits parametrize softmax on row.allowed. Outside that fixed mask every
    derivative is zero. The center derivative is relative to sum(dp) == 0.
    Min rows reverse the center and radius signs, but retain dvalue/dv == q.
    """
    if objective not in ("min", "max"):
        raise ValueError("Use min or max")
    sign = 1 if objective == "max" else -1
    certificate = upper_certificate(row, tuple(sign * rational(x) for x in values))
    if not certificate.strict_transfer_face:
        raise ValueError("Ordinary gradient is not certified on a strict transfer face")
    center = tuple(sign * x for x in certificate.r)
    mean = sum(p * x for p, x in zip(row.nominal, center))
    logits = tuple(p * (x - mean) for p, x in zip(row.nominal, center))
    return {"value": sign * certificate.value, "values": certificate.q,
            "center": center, "radius": sign * 2 * certificate.lam,
            "logits": logits, "certificate": certificate}
