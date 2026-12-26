"""Fixed numeric contracts only; caller authenticates all Reader and feature evidence."""
from fractions import Fraction
import math

Q = 1 << 24
WIDTH = 25
LAMBDA = 1.0 / 1024.0
ETA = 0.5
PHI_LIMIT = Fraction(Q // 48, 2 * Q)
LOWER = [-1.0] * 24 + [0.25]
UPPER = [1.0] * 24 + [0.75]

class InvalidBaselineInput(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise InvalidBaselineInput(message)

def theta_values(theta):
    require(type(theta) in (list, tuple) and len(theta) == WIDTH, "25 Q24 parameters")
    for j, value in enumerate(theta):
        lo, hi = (Q // 4, 3 * Q // 4) if j == 24 else (-Q, Q)
        require(type(value) is int and lo <= value <= hi, "parameter box")
    return tuple(theta)

def feature_rows(phi, count):
    require(count in (16, 256), "fixed batch or full training count")
    require(type(phi) is list and len(phi) == count, "fixed exact feature count")
    checked = []
    for row in phi:
        require(type(row) is list and len(row) == WIDTH, "25 exact feature coordinates")
        require(all(type(x) is Fraction for x in row), "exact Fraction features, never phi_hat/Q")
        require(all(abs(x) <= PHI_LIMIT for x in row[:24]) and row[24] == 1,
                "exact affine feature domain")
        require(sum(map(abs, row[:24]), Fraction()) <= Fraction(1, 4), "feature L1 bound")
        checked.append(tuple(row))
    return tuple(checked)

def target_values(targets, count):
    require(type(targets) is list and len(targets) == count, "target count")
    require(all(type(y) is int and y in (0, 1) for y in targets), "binary targets")
    return tuple(targets)

def reader_scores(scores):
    require(type(scores) is list and len(scores) == 16, "16 original Reader scores")
    require(all(type(x) is int and 0 <= x <= Q for x in scores), "Reader closed domain")
    return tuple(scores)

def fraction_float64_rows(phi):
    # Python float(Fraction) fixes the binary64 conversion once; no phi_hat intermediary.
    return [[float(x) for x in row] for row in phi]

def project_float64(values):
    require(type(values) is list and len(values) == WIDTH, "25 post-update floats")
    projected = []
    for j, value in enumerate(values):
        require(type(value) is float and math.isfinite(value), "finite binary64 candidate")
        rational = Fraction(*value.as_integer_ratio()) * Q
        lower, remainder = divmod(rational.numerator, rational.denominator)
        twice = 2 * remainder
        rounded = (lower if twice < rational.denominator else lower + 1
                   if twice > rational.denominator else lower + (lower & 1))
        lo, hi = (Q // 4, 3 * Q // 4) if j == 24 else (-Q, Q)
        projected.append(min(hi, max(lo, rounded)))
    return projected

def finite_vector(values, count, name):
    require(type(values) is list and len(values) == count, name + " shape")
    require(all(type(v) is float and math.isfinite(v) for v in values), name + " finite binary64")
    return values

def independent_float_gradient(phi64, targets, candidate, parent64):
    """Separate scalar fsum recomputation, never SciPy's returned jac/optimality."""
    n = len(phi64)
    residuals = [math.fsum(a * b for a, b in zip(row, candidate)) - y
                 for row, y in zip(phi64, targets)]
    gradient = [math.fsum(row[j] * residual for row, residual in zip(phi64, residuals)) / n
                + LAMBDA * (candidate[j] - parent64[j]) for j in range(WIDTH)]
    require(all(math.isfinite(x) for x in residuals + gradient), "finite independent KKT arithmetic")
    mapping = [x - min(hi, max(lo, x - g))
               for x, g, lo, hi in zip(candidate, gradient, LOWER, UPPER)]
    return {"gradient": gradient, "projected_gradient": mapping,
            "projected_gradient_inf": max(map(abs, mapping)),
            "objective": 0.5 * math.fsum(x * x for x in residuals) / n
                         + 0.5 * LAMBDA * math.fsum((a - b) ** 2 for a, b in zip(candidate, parent64))}
