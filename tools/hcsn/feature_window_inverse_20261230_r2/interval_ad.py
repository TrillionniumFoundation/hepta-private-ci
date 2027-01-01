"""Outward first-order interval propagation of seven exact HX observations.

The Gaussian CDF value is enclosed monotonically from endpoint series bounds;
its derivative is the exact Gaussian density, not the derivative of a truncated
series. The preconditioner is a fixed matrix of exact finite decimals.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import mpmath as mp


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "tools/hcsn/feature_identifiability_20261230_r2/model.py"
SOURCE_HASH = "8b3a1bd89ae014e77ad52497ac584839070f227a4e7e7bdcc452656d7f5c90f0"
if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SOURCE_HASH:
    raise ValueError("Frozen ideal-expression source differs")
_SPEC = importlib.util.spec_from_file_location("window_inverse_exact_expression", SOURCE)
REF = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(REF)
DESIGN = json.loads((HERE / "DESIGN.json").read_text())
CHANNELS = ("Call", "F", "G")
RADII = ("1e-4", "1e-5", "1e-6", "1e-7", "1e-8", "1e-9", "1e-10", "1e-11", "1e-12")
DPS = 80
CDF_ARGUMENTS = []


def inside_zero(value):
    return bool(value.a <= 0 and value.b >= 0)


def monotone_cdf(value):
    """Exact CDF inclusion, with a proof independent of the derivative rule."""
    if not abs(value).b < 6:
        raise ValueError("Normal CDF requires the declared |argument| < 6")
    CDF_ARGUMENTS.append(value)
    lower, upper = REF.interval_cdf(value.a), REF.interval_cdf(value.b)
    return mp.iv.mpf([lower.a, upper.b])


class Dual:
    __slots__ = ("v", "d")

    def __init__(self, value, derivative=None):
        self.v = mp.iv.mpf(value)
        self.d = [mp.iv.mpf(0) for _ in range(7)] if derivative is None else list(derivative)

    @staticmethod
    def cast(value):
        return value if isinstance(value, Dual) else Dual(value)

    def __add__(self, other):
        other = self.cast(other)
        return Dual(self.v + other.v, [a + b for a, b in zip(self.d, other.d)])

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.v, [-d for d in self.d])

    def __sub__(self, other):
        return self + -self.cast(other)

    def __rsub__(self, other):
        return self.cast(other) + -self

    def __mul__(self, other):
        other = self.cast(other)
        return Dual(self.v * other.v, [a * other.v + self.v * b for a, b in zip(self.d, other.d)])

    __rmul__ = __mul__

    def reciprocal(self):
        if inside_zero(self.v):
            raise ValueError("Derivative expression denominator crosses zero")
        return Dual(1 / self.v, [-d / self.v ** 2 for d in self.d])

    def __truediv__(self, other):
        return self * self.cast(other).reciprocal()

    def __rtruediv__(self, other):
        return self.cast(other) * self.reciprocal()

    def __pow__(self, exponent):
        if not isinstance(exponent, int):
            raise ValueError("This bounded expression requires integer Dual powers")
        if exponent == 0:
            return Dual(1)
        if exponent < 0:
            return (self ** (-exponent)).reciprocal()
        return Dual(self.v ** exponent, [exponent * self.v ** (exponent - 1) * d for d in self.d])


class Context:
    @staticmethod
    def mpf(value):
        return Dual.cast(value)

    @staticmethod
    def exp(value):
        value = Dual.cast(value)
        result = mp.iv.exp(value.v)
        return Dual(result, [result * d for d in value.d])

    @staticmethod
    def log(value):
        value = Dual.cast(value)
        if value.v.a <= 0:
            raise ValueError("Positive logarithm argument required")
        return Dual(mp.iv.log(value.v), [d / value.v for d in value.d])

    @staticmethod
    def sqrt(value):
        value = Dual.cast(value)
        if value.v.a <= 0:
            raise ValueError("Positive square-root argument required")
        result = mp.iv.sqrt(value.v)
        return Dual(result, [d / (2 * result) for d in value.d])


def cdf(value):
    value = Dual.cast(value)
    density = mp.iv.exp(-value.v ** 2 / 2) / mp.iv.sqrt(2 * mp.iv.pi)
    return Dual(monotone_cdf(value.v), [density * d for d in value.d])


def make_model(radius="0", normalized_center=None):
    mp.iv.dps = DPS
    CDF_ARGUMENTS.clear()
    center = [mp.iv.mpf(c) for c in DESIGN["center"]]
    scales = [mp.iv.mpf(c) for c in DESIGN["coordinate_scales"]]
    displacement = [mp.iv.mpf(0) for _ in range(7)] if normalized_center is None else [mp.iv.mpf(c) for c in normalized_center]
    box = mp.iv.mpf([-1, 1]) * mp.iv.mpf(radius)
    coordinates = []
    for index, (value, scale, offset) in enumerate(zip(center, scales, displacement)):
        derivative = [mp.iv.mpf(0) for _ in range(7)]
        derivative[index] = scale
        coordinates.append(Dual(value + scale * (offset + box), derivative))
    theta = REF.physical_theta(coordinates, DESIGN["fixed_maturity"], DESIGN["fixed_coupon"], context=Context)
    return REF.ClosedHX(theta, context=Context, cdf=cdf)


def observe(model, asset):
    asset = Context.mpf(asset)
    if asset.v.a <= model.b.v.b:
        raise ValueError("Only uniformly positive continuation observations are admitted")
    x = Context.log(asset / model.b)
    equity = model.equity(x)
    F, G = model.first_hit(x)
    return (equity / (equity + model.b), F, G), x, equity


def domain(model):
    h, iv = model, mp.iv
    low = (".04", ".01", ".08", "0", "0", ".0001", ".01", ".5", "20")
    high = (".15", ".2", ".8", "1", ".6", ".1", "20", "10", "100")
    margins = {
        "positive_boundary": h.b.v,
        "positive_boundary_denominator": h.boundary_denominator.v,
        "principal_stopping": (h.P - h.alpha * h.b).v,
        "coupon_stopping": (h.C - h.R * h.alpha * h.b).v,
        "local_stopping": (-(h.delta * h.b - (1 - h.tax) * h.C + (h.alpha * h.b - h.P) / h.m)).v,
    }
    for name, y in (("a", h.a), ("minus_a", -h.a), ("zt", h.zt), ("minus_zt", -h.zt)):
        margins["B_ordinary_" + name] = abs((h.z + y).v) - iv.mpf(".001") * (1 + h.z.v)
        margins["A_ordinary_" + name] = abs((h.z - y).v) - iv.mpf(".01") * (1 + h.z.v)
    checks = {
        "strict_original_parameter_box": all(t.v.a > iv.mpf(lo).b and t.v.b < iv.mpf(hi).a for t, lo, hi in zip(h.theta, low, high)),
        "strict_stopping_and_ordinary_quotients": all(v.a > 0 for v in margins.values()),
    }
    return margins, checks


def jacobian_box(radius="0", normalized_center=None, observations=None):
    model = make_model(radius, normalized_center)
    requested = DESIGN["observations"] if observations is None else observations
    cached, rows, values = {}, [], []
    margins, checks = domain(model)
    for item in requested:
        asset, channel = item["asset"], CHANNELS.index(item["channel"])
        if asset not in cached:
            cached[asset] = observe(model, asset)
            margins["raw_log_distance_" + asset] = cached[asset][1].v - mp.iv.mpf(".002")
            margins["positive_equity_" + asset] = cached[asset][2].v
        channels = cached[asset][0]
        values.append(channels[channel].v)
        rows.append(channels[channel].d)
    checks["raw_continuation_and_positive_equity"] = all(v.a > 0 for v in margins.values())
    return {
        "jacobian": rows, "values": values, "model": model, "margins": margins,
        "checks": checks, "maximum_cdf_argument_abs": max(abs(x).b for x in CDF_ARGUMENTS),
    }


def contraction(jacobian, preconditioner=None):
    iv = mp.iv
    A = [[iv.mpf(v) for v in row] for row in (DESIGN["preconditioner"] if preconditioner is None else preconditioner)]
    residual = [[iv.mpf(int(i == j)) - sum(A[i][k] * jacobian[k][j] for k in range(7))
                 for j in range(7)] for i in range(7)]
    row_bounds = [sum(abs(v).b for v in row) for row in residual]
    return {"residual": residual, "row_bounds": row_bounds, "q": max(row_bounds),
            "A_norm": max(sum(abs(v).b for v in row) for row in A)}
