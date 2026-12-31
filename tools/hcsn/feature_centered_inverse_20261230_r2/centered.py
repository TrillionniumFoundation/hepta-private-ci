"""Centered second-order interval inclusion for the frozen finite observer."""
import hashlib
import importlib.util
from pathlib import Path

import mpmath as mp


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = ROOT / "tools/hcsn/feature_window_inverse_20261230_r2"
PINS = {
    OLD / "interval_ad.py": "2af4792223a24714dd19fa3ec0b625cffd7b0f82e4d40d7e9f7c8b39dbaf5009",
    OLD / "DESIGN.json": "1c80b68c78dfb54f61999145d2a0f0b5628d274101d30935ad8e0c5f316e8ff7",
    ROOT / "tools/hcsn/feature_identifiability_20261230_r2/model.py": "8b3a1bd89ae014e77ad52497ac584839070f227a4e7e7bdcc452656d7f5c90f0",
}
for path, expected in PINS.items():
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Frozen source identity changed: " + str(path))
_SPEC = importlib.util.spec_from_file_location("centered_inverse_original", OLD / "interval_ad.py")
M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(M)
DESIGN, REF = M.DESIGN, M.REF
PAIRS = tuple((j, k) for j in range(7) for k in range(j, 7))
INDEX = {(a, b): i for i, (j, k) in enumerate(PAIRS) for a, b in ((j, k), (k, j))}
RADII = ("1e-2", "1e-3", "1e-4", "1e-5", "3e-6", "1e-6", "3e-7", "1e-7", "1e-8")
RADIUS, CENTER_NODES, CACHE = None, True, {}
REFINEMENTS = 0


def upper_sum(values):
    return sum(values, mp.iv.mpf(0)).b


def symmetric(bound):
    return mp.iv.mpf([-1, 1]) * bound.b


def intersect(left, right):
    low, high = max(left.a, right.a), min(left.b, right.b)
    if low > high:
        raise ValueError("Empty Taylor intersection; refusing inconsistent inclusion")
    return mp.iv.mpf([low, high])


def phi_value(value):
    key = (mp.iv.prec, value._mpi_)
    if key not in CACHE:
        CACHE[key] = M.monotone_cdf(value)
    else:
        M.CDF_ARGUMENTS.append(value)
    return CACHE[key]


class Jet:
    __slots__ = ("v", "d", "h", "c", "dc", "active")

    def __init__(self, value, derivative=None, hessian=None, center=None, center_derivative=None, active=None):
        global REFINEMENTS
        iv = mp.iv
        self.v = iv.mpf(value)
        self.c = self.v if center is None else iv.mpf(center)
        self.d = [iv.mpf(0)] * 7 if derivative is None else list(derivative)
        self.h = [iv.mpf(0)] * 28 if hessian is None else list(hessian)
        self.dc = [iv.mpf(0)] * 7 if center_derivative is None else list(center_derivative)
        self.active = derivative is not None if active is None else active
        if CENTER_NODES and self.active and RADIUS is not None and RADIUS.b > 0:
            # H was obtained from already valid child enclosures. Only now
            # intersect this node's value/gradient with its centered Taylor bounds.
            row_norms = [upper_sum(abs(self.h[INDEX[j, k]]).b for k in range(7)) for j in range(7)]
            self.d = [intersect(d, dc + symmetric(RADIUS * norm))
                      for d, dc, norm in zip(self.d, self.dc, row_norms)]
            bound = RADIUS * upper_sum(abs(x).b for x in self.dc)
            bound += RADIUS ** 2 * upper_sum(row_norms) / 2
            self.v = intersect(self.v, self.c + symmetric(bound))
            REFINEMENTS += 1

    @staticmethod
    def cast(value):
        return value if isinstance(value, Jet) else Jet(value)

    def __add__(self, other):
        other = self.cast(other)
        return Jet(self.v + other.v, [a + b for a, b in zip(self.d, other.d)],
                   [a + b for a, b in zip(self.h, other.h)], self.c + other.c,
                   [a + b for a, b in zip(self.dc, other.dc)], self.active or other.active)

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.v, [-v for v in self.d], [-v for v in self.h],
                   -self.c, [-v for v in self.dc], self.active)

    def __sub__(self, other):
        return self + -self.cast(other)

    def __rsub__(self, other):
        return self.cast(other) + -self

    def __mul__(self, other):
        other = self.cast(other)
        d = [a * other.v + self.v * b for a, b in zip(self.d, other.d)]
        h = [self.h[index] * other.v + self.v * other.h[index]
             + self.d[j] * other.d[k] + self.d[k] * other.d[j] for index, (j, k) in enumerate(PAIRS)]
        dc = [a * other.c + self.c * b for a, b in zip(self.dc, other.dc)]
        return Jet(self.v * other.v, d, h, self.c * other.c, dc, self.active or other.active)

    __rmul__ = __mul__

    def unary(self, function, first, second):
        value, slope, curvature = function(self.v), first(self.v), second(self.v)
        return Jet(value, [slope * d for d in self.d],
                   [slope * self.h[index] + curvature * self.d[j] * self.d[k]
                    for index, (j, k) in enumerate(PAIRS)],
                   function(self.c), [first(self.c) * d for d in self.dc], self.active)

    def reciprocal(self):
        if M.inside_zero(self.v):
            raise ValueError("Second-order expression denominator crosses zero")
        return self.unary(lambda v: 1 / v, lambda v: -1 / v ** 2, lambda v: 2 / v ** 3)

    def __truediv__(self, other):
        return self * self.cast(other).reciprocal()

    def __rtruediv__(self, other):
        return self.cast(other) * self.reciprocal()

    def __pow__(self, power):
        if not isinstance(power, int):
            raise ValueError("Only integer powers occur in this frozen expression")
        if power == 0:
            return Jet(1)
        if power < 0:
            return (self ** (-power)).reciprocal()
        if power == 1:
            return self
        return self.unary(lambda v: v ** power, lambda v: power * v ** (power - 1),
                          lambda v: power * (power - 1) * v ** (power - 2))


class Context:
    mpf = staticmethod(Jet.cast)

    @staticmethod
    def exp(value):
        return Jet.cast(value).unary(mp.iv.exp, mp.iv.exp, mp.iv.exp)

    @staticmethod
    def log(value):
        value = Jet.cast(value)
        if value.v.a <= 0:
            raise ValueError("Positive logarithm argument required")
        return value.unary(mp.iv.log, lambda v: 1 / v, lambda v: -1 / v ** 2)

    @staticmethod
    def sqrt(value):
        value = Jet.cast(value)
        if value.v.a <= 0:
            raise ValueError("Positive square-root argument required")
        return value.unary(mp.iv.sqrt, lambda v: 1 / (2 * mp.iv.sqrt(v)),
                           lambda v: -1 / (4 * v * mp.iv.sqrt(v)))


def cdf(value):
    value = Jet.cast(value)
    density = lambda v: mp.iv.exp(-v ** 2 / 2) / mp.iv.sqrt(2 * mp.iv.pi)
    return value.unary(phi_value, density, lambda v: -v * density(v))


def evaluate(radius="0", normalized_center=None, *, centered_nodes=True):
    global RADIUS, CENTER_NODES, REFINEMENTS
    mp.iv.dps = 80
    RADIUS, CENTER_NODES, REFINEMENTS = mp.iv.mpf(radius), centered_nodes, 0
    if RADIUS.a < 0:
        raise ValueError("Nonnegative box radius required")
    CACHE.clear()
    M.CDF_ARGUMENTS.clear()
    offsets = ["0"] * 7 if normalized_center is None else normalized_center
    coordinates = []
    for index, (center, scale, offset) in enumerate(zip(DESIGN["center"], DESIGN["coordinate_scales"], offsets)):
        c = mp.iv.mpf(center) + mp.iv.mpf(scale) * mp.iv.mpf(offset)
        derivative = [mp.iv.mpf(0)] * 7
        derivative[index] = mp.iv.mpf(scale)
        coordinates.append(Jet(c + mp.iv.mpf(scale) * symmetric(RADIUS), derivative,
                               center=c, center_derivative=derivative))
    theta = REF.physical_theta(coordinates, DESIGN["fixed_maturity"], DESIGN["fixed_coupon"], context=Context)
    model = REF.ClosedHX(theta, context=Context, cdf=cdf)
    margins, checks = M.domain(model)
    cache, observations = {}, []
    for item in DESIGN["observations"]:
        asset = item["asset"]
        if asset not in cache:
            if mp.iv.mpf(asset).a <= model.b.v.b:
                raise ValueError("Whole observation interval must stay in continuation")
            x = Context.log(Jet(asset) / model.b)
            equity = model.equity(x)
            F, G = model.first_hit(x)
            cache[asset] = (equity / (equity + model.b), F, G)
            margins["raw_log_distance_" + asset] = x.v - mp.iv.mpf(".002")
            margins["positive_equity_" + asset] = equity.v
        observations.append(cache[asset][M.CHANNELS.index(item["channel"])])
    checks["raw_continuation_and_positive_equity"] = all(v.a > 0 for v in margins.values())
    return {"observations": observations, "model": model, "margins": margins,
            "checks": {k: bool(v) for k, v in checks.items()},
            "refined_nodes": REFINEMENTS,
            "maximum_cdf_argument_abs": max(abs(v).b for v in M.CDF_ARGUMENTS)}


def centered_bound(center, box, radius, preconditioner=None):
    iv = mp.iv
    A = [[iv.mpf(v) for v in row] for row in (DESIGN["preconditioner"] if preconditioner is None else preconditioner)]
    center_J = [v.d for v in center["observations"]]
    residual = [[iv.mpf(int(i == j)) - sum(A[i][l] * center_J[l][j] for l in range(7))
                 for j in range(7)] for i in range(7)]
    H = [[sum(A[i][l] * box["observations"][l].h[p] for l in range(7)) for p in range(28)] for i in range(7)]
    base = [upper_sum(abs(v).b for v in row) for row in residual]
    row_hessian = [upper_sum((1 if j == k else 2) * abs(row[p]).b
                             for p, (j, k) in enumerate(PAIRS)) for row in H]
    bounds = [(a + iv.mpf(radius) * h).b for a, h in zip(base, row_hessian)]
    return {"q": max(bounds), "row_bounds": bounds, "base_row_bounds": base,
            "preconditioned_hessian": H, "hessian_row_absolute_sums": row_hessian,
            "A_norm": max(upper_sum(abs(v).b for v in row) for row in A)}


def point_observer(normalized_coordinates):
    """Rigorous value enclosures at a declared exact-decimal parameter point."""
    iv = mp.iv
    iv.dps = 80
    CACHE.clear()
    M.CDF_ARGUMENTS.clear()
    eta = [iv.mpf(c) + iv.mpf(s) * iv.mpf(z)
           for c, s, z in zip(DESIGN["center"], DESIGN["coordinate_scales"], normalized_coordinates)]
    theta = REF.physical_theta(eta, DESIGN["fixed_maturity"], DESIGN["fixed_coupon"], context=iv)
    model = REF.ClosedHX(theta, context=iv, cdf=phi_value)
    values, cache = [], {}
    for item in DESIGN["observations"]:
        asset = item["asset"]
        if asset not in cache:
            x = iv.log(iv.mpf(asset) / model.b)
            if x.a <= iv.mpf(".002"):
                raise ValueError("Point reference requires raw continuation")
            equity = model.equity(x)
            F, G = model.first_hit(x)
            cache[asset] = (equity / (equity + model.b), F, G)
        values.append(cache[asset][M.CHANNELS.index(item["channel"])])
    return values


def numerical_distance_gate(z1, z2, y1, y2, radius, allowed_distance):
    """Sufficient pairwise gate with computed pointwise forward-error bounds.

    Both exact parameter points must be in an already proved box. This does not
    assert an unproved uniform error bound for the binary64 evaluator.
    """
    iv = mp.iv
    rho, allowed = iv.mpf(radius), iv.mpf(allowed_distance)
    if len(z1) != 7 or len(z2) != 7 or len(y1) != 7 or len(y2) != 7:
        raise ValueError("Exactly seven coordinates and observations required")
    if any(abs(iv.mpf(z)).b > rho.a for z in list(z1) + list(z2)) or allowed.a < 0:
        raise ValueError("Points must be inside the declared proved box")
    exact = [point_observer(z) for z in (z1, z2)]
    numeric = [[iv.mpf(float(y)) for y in values] for values in (y1, y2)]
    eps = [max(abs(v - y).b for v, y in zip(values, observed))
           for values, observed in zip(exact, numeric)]
    discrepancy = max(abs(a - b).b for a, b in zip(*numeric))
    bound = (iv.mpf(140000) * (discrepancy + eps[0] + eps[1])).b
    actual = max(abs(iv.mpf(a) - iv.mpf(b)).b for a, b in zip(z1, z2))
    return {"forward_error_upper_bounds": eps, "numeric_observation_difference_upper": discrepancy,
            "scaled_parameter_distance_upper": bound, "actual_parameter_distance_upper": actual,
            "allowed_distance": allowed, "passed": bool(bound <= allowed.a),
            "reference_value_enclosures": exact}
