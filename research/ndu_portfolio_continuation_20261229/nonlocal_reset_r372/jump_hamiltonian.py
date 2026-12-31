"""Finite prefix Hamiltonian with rational intervals; no scalar-root bisection."""
from fractions import Fraction as F
from math import isqrt


def q(value):
    if type(value) not in (int, str, F):
        raise ValueError("exact finite rational input required")
    return F(value)


def inputs(z, lambdas, jumps, beta):
    z, lambdas, jumps = tuple(map(q, z)), tuple(map(q, lambdas)), tuple(map(q, jumps))
    beta = q(beta)
    if len(z) > 128 or len(lambdas) != len(jumps) or len(lambdas) > 256:
        raise ValueError("finite aligned dimensions required")
    if any(lam <= 0 for lam in lambdas) or beta < 0:
        raise ValueError("delete zero intensity branches; beta>=0 required")
    return z, lambdas, jumps, beta


def square_root_interval(value, bits):
    if value < 0 or type(bits) is not int or not 1 <= bits <= 4096:
        raise ValueError("rational sqrt enclosure contract")
    scale = 1 << bits
    integer = isqrt((value.numerator * scale * scale) // value.denominator)
    low = F(integer, scale)
    high = low if low * low == value else F(integer + 1, scale)
    if not low * low <= value <= high * high:
        raise ArithmeticError("sqrt enclosure failure")
    return low, high


def scalar_energy(s, z, lambdas, jumps):
    if s < 0:
        raise ValueError("nonnegative scalar required")
    return s * s * (1 + sum((v * v for v in z), F(0))) + sum(
        (lam * min(s * d, F(1)) ** 2 for lam, d in zip(lambdas, jumps)), F(0))


def affine_interval(scalar_interval, coefficient, offset=F(0)):
    a, b = (offset + coefficient * s for s in scalar_interval)
    return min(a, b), max(a, b)


def evaluate(z, lambdas, jumps, beta, sqrt_bits=112, before_sqrt=None):
    z, lambdas, jumps, beta = inputs(z, lambdas, jumps, beta)
    if type(sqrt_bits) is not int or not 1 <= sqrt_bits <= 4096:
        raise ValueError("fixed sqrt precision required")
    if beta == 0:
        value = sum((lam * d for lam, d in zip(lambdas, jumps)), F(0))
        return {"value": (value, value), "s": (F(0), F(0)),
                "u": tuple((F(0), F(0)) for _ in z),
                "eta": tuple((lam, lam) for lam in lambdas),
                "gradient_z": tuple((F(0), F(0)) for _ in z),
                "gradient_d": tuple((lam, lam) for lam in lambdas),
                "gradient_lambda": tuple((d, d) for d in jumps),
                "gradient_beta": None, "beta_gradient_scope": "not supplied at beta=0",
                "active_including_ties": (), "ties": (), "prefix_trace": (),
                "sqrt_enclosures": 0, "root_bisections": 0}
    zz = sum((v * v for v in z), F(0))
    d_full = 1 + zz + sum((lam * d * d for lam, d in zip(lambdas, jumps)), F(0))
    denominator = d_full
    mean_jump = sum((lam * d for lam, d in zip(lambdas, jumps)), F(0))
    active_mass = F(0)
    grouped = {}
    for index, d in enumerate(jumps):
        if d > 0:
            grouped.setdefault(d, []).append(index)
    active, trace, exact_threshold = [], [], None
    for d in sorted(grouped, reverse=True):
        indices = tuple(grouped[d])
        threshold = 1 / d
        energy = active_mass + threshold * threshold * denominator
        row = {"d": d, "threshold": threshold, "indices": indices, "energy": energy}
        if energy > beta * beta:
            row["decision"] = "stop-before-group"
            trace.append(row)
            break
        row["decision"] = "include-exact-tie" if energy == beta * beta else "include-group"
        trace.append(row)
        mass = sum((lambdas[i] for i in indices), F(0))
        active_mass += mass
        denominator -= mass * d * d
        mean_jump -= mass * d
        active.extend(indices)
        if energy == beta * beta:
            exact_threshold = threshold
            break
    numerator = beta * beta - active_mass
    if numerator <= 0 or denominator < 1:
        raise ArithmeticError("invalid selected prefix")
    radicand = numerator / denominator
    if exact_threshold is None:
        if before_sqrt is not None:
            before_sqrt()
        raw_s = square_root_interval(radicand, sqrt_bits)
        sqrt_count = 1
    else:
        if exact_threshold * exact_threshold != radicand:
            raise ArithmeticError("tie grouping inconsistency")
        raw_s = (exact_threshold, exact_threshold)
        sqrt_count = 0
    s = max(raw_s[0], beta / d_full), min(raw_s[1], beta)
    if not 0 < s[0] <= s[1] or not s[0] ** 2 <= radicand <= s[1] ** 2:
        raise ArithmeticError("positive clipped scalar enclosure")
    if not scalar_energy(s[0], z, lambdas, jumps) <= beta * beta <= scalar_energy(s[1], z, lambdas, jumps):
        raise ArithmeticError("complete scalar equation not enclosed")
    active_set = set(active)
    u = tuple(affine_interval(s, -v) for v in z)
    eta, gradient_lambda = [], []
    for index, (lam, d) in enumerate(zip(lambdas, jumps)):
        if index in active_set:
            eta.append((F(0), F(0)))
            gradient_lambda.append((1 / (2 * s[1]), 1 / (2 * s[0])))
        else:
            a, b = (lam * max(F(0), 1 - scalar * d) for scalar in s)
            eta.append((min(a, b), max(a, b)))
            gradient_lambda.append((d - s[1] * d * d / 2, d - s[0] * d * d / 2))
    value = beta + mean_jump - denominator * s[1], beta + mean_jump - denominator * s[0]
    ties = tuple(i for i, d in enumerate(jumps)
                 if exact_threshold is not None and exact_threshold * d == 1)
    return {"value": value, "s": s, "raw_sqrt_interval": raw_s, "s_squared": radicand,
            "u": u, "eta": tuple(eta), "gradient_z": u, "gradient_d": tuple(eta),
            "gradient_lambda": tuple(gradient_lambda),
            "gradient_beta": (1 - beta / s[0], 1 - beta / s[1]),
            "active_including_ties": tuple(sorted(active)), "ties": ties, "prefix_trace": tuple(trace),
            "active_mass": active_mass, "B": numerator, "D": denominator, "M": mean_jump,
            "sqrt_enclosures": sqrt_count, "root_bisections": 0,
            "scope": "true real Hamiltonian and first-gradient intervals; no classical Hessian claim"}
