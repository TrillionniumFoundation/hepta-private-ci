"""Exact interval clock-shape operators for the R15 constant-drift control.

Pure functions: no file, process, model or field is created at import.
The clock is s*(1+vartheta*exp(-alpha*x)); the drift is -beta.
All tuples are outward Q192 intervals. Nominal quadratic roots are explicitly
distinguished from the true uncertain-moment target root.
"""
from fractions import Fraction
from math import isqrt
import re

Q = 1 << 192
RATIONAL = re.compile(r"[+-]?[0-9]+(?:/[+-]?[1-9][0-9]*)?\Z")
PARAMETER_ABI = "hepta.hcsn.clock-shape.vartheta-scale.le.v1"


def rational(value):
    if isinstance(value, bool):
        raise TypeError("boolean is not a scientific scalar")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str) and RATIONAL.fullmatch(value):
        return Fraction(value)
    raise TypeError("expected exact integer or rational")


def pair(value):
    if isinstance(value, (tuple, list)):
        if len(value) != 2:
            raise ValueError("interval shape")
        lo, hi = (rational(x) for x in value)
    else:
        lo = hi = rational(value)
    if lo > hi:
        raise ValueError("reversed interval")
    return lo, hi


def midpoint(value):
    lo, hi = pair(value)
    return (lo + hi) / 2


class Arithmetic:
    def __init__(self, budget):
        self.budget = budget

    def rounded(self, lo, hi):
        self.budget.tick("interval_roundings", 2)
        if lo > hi:
            raise ArithmeticError("reversed arithmetic interval")
        return (Fraction((lo.numerator * Q) // lo.denominator, Q),
                Fraction(-((-hi.numerator * Q) // hi.denominator), Q))

    def add(self, left, right):
        self.budget.tick("interval_operations")
        a, b = pair(left), pair(right)
        return self.rounded(a[0] + b[0], a[1] + b[1])

    def sub(self, left, right):
        self.budget.tick("interval_operations")
        a, b = pair(left), pair(right)
        return self.rounded(a[0] - b[1], a[1] - b[0])

    def mul(self, left, right):
        self.budget.tick("interval_operations")
        a, b = pair(left), pair(right)
        values = tuple(x * y for x in a for y in b)
        return self.rounded(min(values), max(values))

    def div(self, left, right):
        self.budget.tick("interval_operations")
        a, b = pair(left), pair(right)
        if b[0] <= 0 <= b[1]:
            raise ZeroDivisionError("interval denominator contains zero")
        values = tuple(x / y for x in a for y in b)
        return self.rounded(min(values), max(values))

    def square(self, value):
        self.budget.tick("interval_operations")
        lo, hi = pair(value)
        minimum = Fraction(0) if lo <= 0 <= hi else min(lo * lo, hi * hi)
        return self.rounded(minimum, max(lo * lo, hi * hi))


def five_moments(*, beta, alpha, a, D, error_kernels, budget):
    """Closed forms, requiring alpha*a<1 for the pinned kernel implementation."""
    budget.tick("five_moment_constructions")
    beta, alpha, a, D = map(rational, (beta, alpha, a, D))
    if min(beta, alpha, a, D) <= 0 or alpha * a >= 1:
        raise ValueError("positive constants and alpha*a<1 required")
    ar = Arithmetic(budget)
    all_kernels = error_kernels.kernels(alpha, a, budget)
    z = all_kernels["e"]
    one_minus_z = ar.sub(1, z)
    one_minus_z2 = ar.sub(1, ar.square(z))
    values = {
        "m0": ar.rounded(a / beta, a / beta),
        "m1": ar.div(one_minus_z, alpha * (beta + D * alpha)),
        "V00": ar.rounded(2 * D * a / beta ** 3, 2 * D * a / beta ** 3),
        "V01": ar.mul(2 * D / (alpha * beta * (beta + D * alpha) ** 2),
                       one_minus_z),
        "V11": ar.mul(D / (alpha * (beta + D * alpha) ** 2
                              * (beta + 2 * D * alpha)), one_minus_z2),
    }
    return {"constants": {"beta": beta, "alpha": alpha, "a": a, "D": D},
            "moments": values, "exp_interval": z,
            "all_kernel_values_retained": all_kernels,
            "new_ODE_solves": 0, "new_quadrature_calls": 0}


def at_shape(moments, vartheta, budget):
    budget.tick("shape_queries")
    t = rational(vartheta)
    if not -1 < t < 1:
        raise ValueError("clock shape requires abs(vartheta)<1")
    ar = Arithmetic(budget)
    m = ar.add(moments["m0"], ar.mul(t, moments["m1"]))
    v = ar.add(ar.add(moments["V00"], ar.mul(2*t, moments["V01"])),
               ar.mul(t*t, moments["V11"]))
    if m[0] <= 0 or v[0] <= 0:
        raise ValueError("mean or variance not strictly positive")
    C = ar.div(v, ar.square(m))
    return {"vartheta": t, "m": m, "v": v, "C": C}


def decreasing_branch(moments, branch, budget):
    """Prove strict C decrease on one fixed closed subinterval of (-1,1)."""
    budget.tick("branch_checks")
    left, right = pair(branch)
    if not -1 < left < right < 1:
        raise ValueError("invalid clock branch")
    ar = Arithmetic(budget)
    m0, m1 = moments["m0"], moments["m1"]
    if pair(m1)[0] < 0:
        raise ValueError("nonnegative reward required")
    A = ar.sub(ar.mul(m0, moments["V01"]), ar.mul(m1, moments["V00"]))
    B = ar.sub(ar.mul(m0, moments["V11"]), ar.mul(m1, moments["V01"]))
    g_left, g_right = ar.add(A, ar.mul(left, B)), ar.add(A, ar.mul(right, B))
    g = (min(g_left[0], g_right[0]), max(g_left[1], g_right[1]))
    m = ar.add(m0, ar.mul((left, right), m1))
    if g[1] >= 0 or m[0] <= 0:
        raise ValueError("fixed branch does not prove strict decrease")
    derivative_abs = ar.div(ar.mul(-2, g), ar.mul(ar.square(m), m))
    lo, hi = at_shape(moments, left, budget), at_shape(moments, right, budget)
    return {"branch": (left, right), "A": A, "B": B, "affine_numerator": g,
            "mean": m, "derivative_abs": derivative_abs,
            "left": lo, "right": hi, "strictly_decreasing": True}

def sqrt_rational(value, budget):
    budget.tick("algebraic_sqrt_calls")
    x = rational(value)
    if x < 0:
        raise ValueError("negative discriminant")
    scaled_numerator = x.numerator * Q * Q
    lower_integer = isqrt(scaled_numerator // x.denominator)
    exact = lower_integer * lower_integer * x.denominator == scaled_numerator
    return (Fraction(lower_integer, Q),
            Fraction(lower_integer if exact else lower_integer + 1, Q))


def invert_shape(moments, C_target, branch_info, budget):
    """One algebraic proposal; terminal residual bounds the true branch root."""
    budget.tick("algebraic_inverse_calls")
    target = rational(C_target)
    if target <= 0:
        raise ValueError("positive normalized variability target required")
    left, right = branch_info["branch"]
    if not (branch_info["strictly_decreasing"]
            and branch_info["derivative_abs"][0] > 0
            and branch_info["right"]["C"][1] < target
            < branch_info["left"]["C"][0]):
        raise ValueError("target outside strictly bracketed fixed branch")
    ar = Arithmetic(budget)
    a = ar.sub(moments["V11"], ar.mul(target, ar.square(moments["m1"])))
    b = ar.mul(2, ar.sub(moments["V01"],
                         ar.mul(target, ar.mul(moments["m0"], moments["m1"]))))
    c = ar.sub(moments["V00"], ar.mul(target, ar.square(moments["m0"])))
    nominal = tuple(midpoint(x) for x in (a, b, c))
    aa, bb, cc = nominal
    details = {"coefficients": {"a": a, "b": b, "c": c},
               "nominal_coefficients": nominal}
    if a == (0, 0):
        if b[0] <= 0 <= b[1]:
            if b == (0, 0) and c == (0, 0):
                raise ValueError("nonidentifiable constant target equation")
            raise ValueError("degenerate or uncertain linear coefficient")
        budget.tick("linear_inverse_calls")
        roots = [ar.div(-cc, bb)]
        details["equation_kind"] = "linear"
    elif a[0] <= 0 <= a[1]:
        raise ValueError("uncertain quadratic leading coefficient")
    else:
        budget.tick("quadratic_calls")
        discriminant = ar.sub(ar.square(b), ar.mul(4, ar.mul(a, c)))
        if discriminant[0] <= 0:
            raise ValueError("uncertain, negative or repeated discriminant")
        nominal_discriminant = bb * bb - 4 * aa * cc
        sqrt_interval = sqrt_rational(nominal_discriminant, budget)
        sign_b = 1 if bb >= 0 else -1
        stable_q = ar.mul(Fraction(-1, 2), ar.add(bb, ar.mul(sign_b, sqrt_interval)))
        if stable_q[0] <= 0 <= stable_q[1]:
            raise ValueError("stable quadratic denominator contains zero")
        roots = [ar.div(stable_q, aa), ar.div(cc, stable_q)]
        details.update(equation_kind="quadratic",
                       discriminant=discriminant,
                       nominal_discriminant=nominal_discriminant,
                       sqrt_interval=sqrt_interval, stable_q=stable_q)
    contained = [i for i, root in enumerate(roots) if left <= root[0] <= root[1] <= right]
    excluded = [i for i, root in enumerate(roots) if root[1] < left or root[0] > right]
    if len(contained) != 1 or len(contained) + len(excluded) != len(roots):
        raise ValueError("nominal roots not separated on the frozen branch")
    selected = roots[contained[0]]
    proposed = midpoint(selected)
    observation = at_shape(moments, proposed, budget)
    residual = max(abs(observation["C"][0] - target),
                   abs(observation["C"][1] - target))
    radius = ar.rounded(residual / branch_info["derivative_abs"][0],
                        residual / branch_info["derivative_abs"][0])[1]
    true_root = (max(left, proposed - radius), min(right, proposed + radius))
    if true_root[0] > true_root[1]:
        raise ArithmeticError("empty true branch root enclosure")
    return dict(details, target=target, nominal_roots=roots,
                selected_nominal_root_index=contained[0],
                nominal_root_enclosure=selected, proposal=proposed,
                proposal_observation=observation,
                true_branch_root_enclosure=true_root,
                true_root_distance_upper=radius,
                iterative_root_calls=0)

def scale_for_rate(shape_observation, rate_target, refractory, budget):
    budget.tick("scale_proposals")
    rate, h = map(rational, (rate_target, refractory))
    m = pair(shape_observation["m"])
    if rate <= 0 or h < 0 or h * rate >= 1 or m[0] <= 0:
        raise ValueError("positive attainable rate and mean required")
    return (1 / rate - h) / midpoint(m)


def observe(moments, vartheta, scale, refractory, budget):
    budget.tick("physical_observations")
    s, h = map(rational, (scale, refractory))
    if s <= 0 or h < 0:
        raise ValueError("positive clock scale and nonnegative refractory required")
    shape = at_shape(moments, vartheta, budget)
    ar = Arithmetic(budget)
    total_mean = ar.add(h, ar.mul(s, shape["m"]))
    total_variance = ar.mul(s * s, shape["v"])
    rate = ar.div(1, total_mean)
    Fano = ar.div(total_variance, ar.square(total_mean))
    return {"shape": shape, "scale": s, "refractory": h,
            "total_mean": total_mean, "total_variance": total_variance,
            "rate": rate, "Fano": Fano,
            "runtime_adopted": False}
