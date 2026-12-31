"""Ideal fixed-BASE HX field and a full-domain, error-gated polynomial compiler.

No financial evaluation occurs at import.  The approximation is continuous;
the ideal target never uses R11's local Taylor/blending implementation.
"""
from fractions import Fraction
import bisect
import math

import mpmath as mp

from .interval_core import (
    Budget, Gaussian, DPS, DEGREE, TOLERANCE, PATCH_TOLERANCE,
    bounds, hull, intersect, interval_json, iv_fraction, magnitude,
    midpoint_float, real64, require_binary64,
)

BASE = (.08, .02, .23, .6, .27, .01, 1., 6.39, 61.68)
LEFT, RIGHT = Fraction(0), Fraction(16)
MAX_DEPTH, MAX_LEAVES = 12, 256


def rational(value):
    return Fraction.from_float(float(value))


def exact_coordinate(value):
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return Fraction(value)
    return Fraction.from_float(real64(value))


def add_series(left, right):
    return [a + b for a, b in zip(left, right)]


class FixedHX:
    def __init__(self, budget=None):
        self.budget = Budget() if budget is None else budget
        require_binary64()
        mp.iv.dps = DPS
        self.gaussian = Gaussian(self.budget)
        self.budget.tick("boundary_calls")
        self.budget.events.append({"stage": "boundary", "status": "started"})
        self.base_ratios = tuple(Fraction.from_float(value) for value in BASE)
        p = tuple(iv_fraction(value) for value in self.base_ratios)
        (self.r, self.delta, self.sigma, self.alpha, self.tax,
         self.liquidity, self.m, self.C, self.P) = p
        self.s2, self.D = self.sigma**2, self.sigma**2 / 2
        self.R = self.r + self.liquidity
        self.mu = self.r - self.delta - self.D
        self.a = self.mu / self.s2
        self.z = mp.iv.sqrt(self.a**2 + 2 * self.r / self.s2)
        self.zt = mp.iv.sqrt(self.a**2 + 2 * self.R / self.s2)
        self.eta, self.gamma = self.z - self.a, self.z + self.a
        self.s = self.sigma  # Fixed maturity is the exact number one.
        self.discount = mp.iv.exp(-self.R)
        self.qf = self.P - self.C / self.R
        self.K = (1 - self.tax) * self.C
        self.cost = self.K + (1 - self.discount) * self.qf
        self.phi_z = self.gaussian.cdf(self.z * self.s)
        self.phi_minus_z = self.gaussian.cdf(-self.z * self.s)
        self.phi_y = {}
        for name, y in (("a", self.a), ("zt", self.zt)):
            self.phi_y[name] = (self.gaussian.cdf(y * self.s),
                                self.gaussian.cdf(-y * self.s))
        self.IF = self._B(self.a, self.phi_y["a"][0]) + self._B(-self.a, self.phi_y["a"][1])
        self.IG = self._B(self.zt, self.phi_y["zt"][0]) + self._B(-self.zt, self.phi_y["zt"][1])
        self.denominator = self.D * (self.gamma + 1) + self.alpha * self.IG
        if bounds(self.denominator)[0] <= 0:
            raise ArithmeticError("Boundary denominator is not strictly positive")
        self.b = (self.cost / self.eta + self.discount * self.qf * self.IF
                  + self.C / self.R * self.IG) / self.denominator
        self.H = self.alpha * self.b - self.C / self.R
        self.w0 = self.delta * self.b - self.K + self.alpha * self.b - self.P
        self.admission = self._admit()
        self.origin_seeds = 0
        self.near_zero_intersections = 0
        self.last_jet = None
        self.budget.events.append({"stage": "boundary", "status": "completed",
                                   "admission": self.admission})

    def _B(self, y, cdf_y):
        if magnitude(self.z + y) == 0 or bounds(abs(self.z + y))[0] <= Fraction(8, 100):
            raise ArithmeticError("Fixed nonresonant boundary quotient not admitted")
        return (cdf_y - mp.iv.exp((self.z**2 - y**2) * self.s**2 / 2)
                * self.phi_minus_z) / (self.z + y)

    def _admit(self):
        margins = {
            "b_above_10": self.b - 10, "b_below_100": 100 - self.b,
            "principal_margin_above_1.57": self.P - self.alpha * self.b - iv_fraction(Fraction(157, 100)),
            "coupon_margin_above_.8508": self.C - self.R * self.alpha * self.b - iv_fraction(Fraction(8508, 10000)),
            "negative_origin_flow": -self.w0, "eta_above_one": self.eta - 1,
            "positive_financial_drift": self.mu, "negative_qf": -self.qf,
        }
        for y in (self.a, -self.a, self.zt, -self.zt):
            if bounds(abs(self.z - y))[0] <= Fraction(8, 100):
                raise ArithmeticError("Fixed nonresonant equity quotient not admitted")
        if any(bounds(value)[0] <= 0 for value in margins.values()):
            raise ArithmeticError("Ideal BASE financial admission not established")
        return {"accepted": True, "base_ratios": [str(value) for value in self.base_ratios],
                "boundary": interval_json(self.b), "margins": {
                    key: interval_json(value) for key, value in margins.items()}}

    def _weighted_cdf_jet(self, x, rate, shift, order):
        """Derivatives / n! of exp(rate*x)*Phi(shift-x/s), at every x in I."""
        argument = shift - x / self.s
        density = self.gaussian.exp_phi(rate * x, argument)
        values = [self.gaussian.exp_cdf(rate * x, argument)]
        densities = [density]
        linear = rate + shift / self.s - x / self.s2
        for index in range(order):
            values.append((rate * values[-1] - densities[index] / self.s) / (index + 1))
            if index + 1 < order:
                previous = mp.iv.mpf(0) if index == 0 else densities[index - 1]
                densities.append((linear * densities[index] - previous / self.s2) / (index + 1))
        return values

    def _raw_equity_seed(self, x, F, G):
        exponential = mp.iv.exp(-self.gamma * x)
        plus = self._weighted_cdf_jet(x, -self.gamma, self.z * self.s, 1)
        minus = self._weighted_cdf_jet(x, self.eta, -self.z * self.s, 1)
        common = [plus[0] + minus[0] - exponential * self.phi_z,
                  plus[1] + minus[1] + self.gamma * exponential * self.phi_z]

        def A_seed(name, y, probability):
            positive, negative = self.phi_y[name]
            reciprocal_sum = 1 / (self.z - y) + 1 / (self.z + y)
            constant = positive / (self.z - y) + negative / (self.z + y)
            prefactor = mp.iv.exp((self.z**2 - y**2) * self.s**2 / 2)
            return [exponential * constant
                    + (prefactor * common[0] - probability[0]) * reciprocal_sum,
                    -self.gamma * exponential * constant
                    + (prefactor * common[1] - probability[1]) * reciprocal_sum]

        Af, Ag = A_seed("a", self.a, F), A_seed("zt", self.zt, G)
        value = self.b * mp.iv.exp(x)
        value -= self.delta * self.b * exponential / (self.z * self.s2 * (self.gamma + 1))
        value -= self.cost / (self.z * self.s2) * (1 / self.eta - (exponential - 1) / self.gamma)
        value += (self.discount * self.qf * Af[0] - self.H * Ag[0]) / (self.z * self.s2)
        derivative = self.b * mp.iv.exp(x)
        derivative += self.delta * self.b * self.gamma * exponential / (self.z * self.s2 * (self.gamma + 1))
        derivative -= self.cost * exponential / (self.z * self.s2)
        derivative += (self.discount * self.qf * Af[1] - self.H * Ag[1]) / (self.z * self.s2)
        return intersect(value, 0), intersect(derivative, 0)

    def jet(self, left, right=None, order=DEGREE + 1):
        """Interval coefficients containing g^(n)(x)/n! for every x in [l,r]."""
        left = exact_coordinate(left)
        right = left if right is None else exact_coordinate(right)
        if (isinstance(order, bool) or not isinstance(order, int)
                or not LEFT <= left <= right <= RIGHT or not 0 <= order <= DEGREE + 1):
            raise ValueError("Fixed field interval/order outside the declared domain")
        self.budget.tick("field_jets")
        event = {"stage": "field_jet", "left": str(left), "right": str(right),
                 "order": order, "status": "started"}
        self.budget.events.append(event)
        x = hull(left, right)
        needed = max(order, 1)
        f1 = self._weighted_cdf_jet(x, mp.iv.mpf(0), -self.a * self.s, needed)
        f2 = self._weighted_cdf_jet(x, -2 * self.a, self.a * self.s, needed)
        g1 = self._weighted_cdf_jet(x, -self.a + self.zt, -self.zt * self.s, needed)
        g2 = self._weighted_cdf_jet(x, -self.a - self.zt, self.zt * self.s, needed)
        F, G = add_series(f1, f2), add_series(g1, g2)
        F[0], G[0] = intersect(F[0], 0, 1), intersect(G[0], 0, 1)
        if left == right == 0:
            F[0] = G[0] = mp.iv.mpf(1)
            seeds = (mp.iv.mpf(0), mp.iv.mpf(0))
            self.origin_seeds += 1
        else:
            seeds = self._raw_equity_seed(x, F, G)
        cash = self.delta * self.b * mp.iv.exp(x) - self.cost - self.discount * self.qf * F[0] + self.H * G[0]
        if 0 < right <= Fraction(1, 8) and bounds(cash)[1] < 0:
            # w is increasing: cover [0,right], not merely the query subinterval.
            low_w, high_w = -bounds(cash)[1], -bounds(self.w0)[0]
            lower = iv_fraction(low_w) * mp.iv.exp(-self.gamma * iv_fraction(right)) / self.D
            upper = iv_fraction(high_w) * mp.iv.exp(self.eta * iv_fraction(right)) / self.D
            e_bound = hull(bounds(lower * x**2 / 2)[0], bounds(upper * x**2 / 2)[1])
            d_bound = hull(bounds(lower * x)[0], bounds(upper * x)[1])
            seeds = (intersect(seeds[0], *bounds(e_bound)),
                     intersect(seeds[1], *bounds(d_bound)))
            self.near_zero_intersections += 1
        E = list(seeds)
        exp_coefficient = self.delta * self.b * mp.iv.exp(x)
        for index in range(max(0, order - 1)):
            flow = exp_coefficient - self.discount * self.qf * F[index] + self.H * G[index]
            if index == 0:
                flow -= self.cost
            E.append((self.r * E[index] - self.mu * (index + 1) * E[index + 1] - flow)
                     / (self.D * (index + 1) * (index + 2)))
            exp_coefficient /= index + 1
        denominator = E[0] + self.b
        if bounds(denominator)[0] <= 0:
            raise ArithmeticError("Normalized Call denominator not positive")
        reciprocal = [1 / denominator]
        for index in range(1, order + 1):
            reciprocal.append(-sum((E[k] * reciprocal[index - k] for k in range(1, index + 1)),
                                   mp.iv.mpf(0)) / denominator)
        call = [intersect(1 - self.b * reciprocal[0], 0, 1)]
        call.extend(-self.b * coefficient for coefficient in reciprocal[1:])
        answer = [call[index] - G[index] for index in range(order + 1)]
        answer[0] = intersect(answer[0], -1, 1)
        if left == right == 0:
            answer[0] = mp.iv.mpf(-1)
        self.last_jet = {"interval": [str(left), str(right)], "order": order,
                         "E": [interval_json(value) for value in E],
                         "F": [interval_json(value) for value in F[:order + 1]],
                         "G": [interval_json(value) for value in G[:order + 1]],
                         "g": [interval_json(value) for value in answer]}
        event["status"] = "completed"
        return answer


def patch_bound(record):
    """Recompute the uniform error using exact rational saved evidence."""
    left, right = Fraction(record["left"]), Fraction(record["right"])
    width = right - left
    p = [rational(real64(value)) for value in record["taylor_coefficients"]]
    q = [rational(real64(value)) for value in record["q_coefficients"]]
    if width <= 0 or len(p) != DEGREE + 1 or len(q) != DEGREE - 1:
        raise ValueError("Malformed polynomial patch")
    if len(record["left_jet"]) != DEGREE + 1:
        raise ValueError("Missing Taylor coefficient inclusion")
    coefficient_error = Fraction(0)
    for index, (coefficient, limits) in enumerate(zip(p, record["left_jet"])):
        lo, hi = map(Fraction, limits)
        if lo > hi:
            raise ValueError("Reversed coefficient interval")
        coefficient_error += max(abs(coefficient - lo * width**index),
                                 abs(coefficient - hi * width**index))
    lo, hi = map(Fraction, record["next_derivative"])
    if lo > hi:
        raise ValueError("Reversed derivative interval")
    remainder = max(abs(lo), abs(hi)) * width**(DEGREE + 1)
    beta = coefficient_error + remainder
    errors = []
    values = []
    for node in (record["left_node"], record["right_node"]):
        value = rational(real64(node["value"]))
        lower, upper = map(Fraction, node["inclusion"])
        if lower > upper:
            raise ValueError("Reversed node interval")
        values.append(value)
        errors.append(max(abs(value - lower), abs(value - upper)))
    exact_q = [-sum(p[index + 2:], Fraction(0)) for index in range(DEGREE - 1)]
    q_rounding = sum((abs(a - b) for a, b in zip(q, exact_q)), Fraction(0))
    norm = abs(values[0]) + abs(values[1]) + sum(map(abs, q), Fraction(0))
    unit_roundoff = Fraction(1, 2**53)
    gamma64 = 64 * unit_roundoff / (1 - 64 * unit_roundoff)
    floating = gamma64 * (1 + norm) + Fraction(1, 2**900)
    total = 2 * beta + max(errors) + q_rounding / 4 + floating
    return {"coefficient_error": coefficient_error, "taylor_remainder": remainder,
            "beta": beta, "node_error": max(errors), "q_rounding": q_rounding,
            "coefficient_norm": norm, "floating_error": floating, "total": total}


class FieldCompiler:
    def __init__(self, model, record_attempt=None):
        self.model, self.budget = model, model.budget
        self.record_attempt = record_attempt
        self.nodes, self.attempts, self.accepted = {}, [], []
        self.last_result = None

    def node(self, location):
        location = Fraction(location)
        if location not in self.nodes:
            coefficients = self.model.jet(location, order=DEGREE)
            value, error = midpoint_float(coefficients[0])
            self.nodes[location] = {
                "coefficients": coefficients,
                "saved": {"x": str(location), "value": value,
                          "inclusion": interval_json(coefficients[0]), "error": str(error)},
            }
            if error > Fraction(1, 10**14):
                raise ArithmeticError("Frozen point precision gate not met")
        return self.nodes[location]

    def attempt(self, left, right, depth):
        self.budget.tick("cell_attempts")
        record = {"left": str(left), "right": str(right), "depth": depth,
                  "status": "started"}
        self.attempts.append(record)
        if self.record_attempt is not None:
            self.record_attempt(record)
        width = right - left
        left_node, right_node = self.node(left), self.node(right)
        over_cell = self.model.jet(left, right, DEGREE + 1)
        p = [midpoint_float(value * iv_fraction(width**index))[0]
             for index, value in enumerate(left_node["coefficients"])]
        exact_q = [-sum((rational(value) for value in p[index + 2:]), Fraction(0))
                   for index in range(DEGREE - 1)]
        q = [float(value) for value in exact_q]
        if not all(math.isfinite(value) for value in q):
            raise ArithmeticError("Nonfinite stored coefficients")
        record.update({
            "left_node": left_node["saved"], "right_node": right_node["saved"],
            "left_jet": [interval_json(value) for value in left_node["coefficients"]],
            "next_derivative": interval_json(over_cell[DEGREE + 1]),
            "taylor_coefficients": p, "q_coefficients": q,
        })
        error = patch_bound(record)
        record["error_terms"] = {key: str(value) for key, value in error.items()}
        admitted = (error["beta"] <= PATCH_TOLERANCE
                    and error["coefficient_norm"] <= 2**32
                    and error["total"] <= TOLERANCE)
        record["status"] = "accepted" if admitted else "subdivide"
        if self.record_attempt is not None:
            self.record_attempt(record)
        return record, admitted

    def build(self):
        pending = [(LEFT, RIGHT, 0)]
        self.last_result = {"schema": "hcsn.ideal_hx_uniform_field.v1", "status": "building",
                            "base_ratios": [str(value) for value in self.model.base_ratios],
                            "degree": DEGREE, "tolerance": str(TOLERANCE),
                            "saturation_location": "16", "patches": self.accepted,
                            "attempts": self.attempts, "admission": self.model.admission}
        while pending:
            self.budget.checkpoint()
            left, right, depth = pending.pop()
            record, accepted = self.attempt(left, right, depth)
            if accepted:
                if len(self.accepted) >= MAX_LEAVES:
                    raise RuntimeError("Declared accepted-leaf budget exhausted")
                self.accepted.append(record)
            else:
                if depth >= MAX_DEPTH:
                    record["status"] = "rejected_depth_limit"
                    raise RuntimeError("Declared subdivision-depth budget exhausted")
                middle = (left + right) / 2
                pending.extend(((middle, right, depth + 1), (left, middle, depth + 1)))
        self.accepted.sort(key=lambda item: Fraction(item["left"]))
        self.last_result["maximum_error"] = str(max(patch_bound(row)["total"] for row in self.accepted))
        self.last_result["origin_seeds"] = self.model.origin_seeds
        self.last_result["near_zero_intersections"] = self.model.near_zero_intersections
        candidate = dict(self.last_result, status="accepted")
        CompiledField(candidate)  # Exact arithmetic validates complete coverage.
        self.last_result["status"] = "accepted"
        return self.last_result



def _canonical_patch(source):
    """Own one immutable-value snapshot before validating or evaluating it."""
    def node(item):
        return {"x": Fraction(item["x"]), "value": real64(item["value"]),
                "inclusion": tuple(Fraction(value) for value in item["inclusion"])}
    return {
        "left": Fraction(source["left"]), "right": Fraction(source["right"]),
        "left_node": node(source["left_node"]), "right_node": node(source["right_node"]),
        "left_jet": tuple(tuple(Fraction(value) for value in limits) for limits in source["left_jet"]),
        "next_derivative": tuple(Fraction(value) for value in source["next_derivative"]),
        "taylor_coefficients": tuple(real64(value) for value in source["taylor_coefficients"]),
        "q_coefficients": tuple(real64(value) for value in source["q_coefficients"]),
    }


class CompiledField:
    """Owned immutable binary64 runtime; no caller containers or Real objects.

    The accepted proof bounds concern the fixed BASE only. Other real state
    inputs are first converted to binary64; this is not an arbitrary-precision API.
    """
    __slots__ = ("_runtime", "_ends", "_budget")

    def __setattr__(self, name, value):
        raise AttributeError("CompiledField runtime is immutable")

    def __delattr__(self, name):
        raise AttributeError("CompiledField runtime is immutable")

    def __init__(self, data, budget=None):
        require_binary64()
        if (data.get("schema") != "hcsn.ideal_hx_uniform_field.v1"
                or data.get("status") != "accepted"
                or data.get("degree") != DEGREE
                or data.get("admission", {}).get("accepted") is not True
                or Fraction(data.get("tolerance", "-1")) != TOLERANCE
                or Fraction(data.get("saturation_location", "-1")) != RIGHT):
            raise ValueError("Unaccepted field representation")
        if tuple(map(Fraction, data.get("base_ratios", []))) != tuple(map(rational, BASE)):
            raise ValueError("Compiled field does not target the exact frozen BASE")
        patches = data.get("patches", [])
        if not 1 <= len(patches) <= MAX_LEAVES:
            raise ValueError("Invalid number of patches")
        expected, previous_value = LEFT, None
        runtime = []
        for supplied in patches:
            # Convert exactly once; all subsequent verification uses this snapshot.
            row = _canonical_patch(supplied)
            left, right = row["left"], row["right"]
            width = right - left
            if left != expected or not left < right <= RIGHT:
                raise ValueError("Patches contain a gap, overlap, or invalid endpoint")
            if (width < Fraction(16, 2**MAX_DEPTH)
                    or (left / width).denominator != 1
                    or rational(float(left)) != left or rational(float(right)) != right
                    or width.numerator != 1 and width.denominator != 1
                    or width.numerator & (width.numerator - 1)
                    or width.denominator & (width.denominator - 1)
                    or (left and width > left)):
                raise ValueError("Patch does not meet the dyadic coordinate contract")
            if row["left_node"]["x"] != left or row["right_node"]["x"] != right:
                raise ValueError("Node identity does not match patch endpoints")
            left_value, right_value = row["left_node"]["value"], row["right_node"]["value"]
            if previous_value is not None and left_value.hex() != previous_value.hex():
                raise ValueError("Polynomial patches are not exactly continuous")
            error = patch_bound(row)
            if (error["beta"] > PATCH_TOLERANCE or error["coefficient_norm"] > 2**32
                    or error["node_error"] > Fraction(1, 10**14)
                    or error["total"] > TOLERANCE):
                raise ValueError("Uniform field error gate not met")
            runtime.append((float(left), float(right), left_value, right_value,
                            row["q_coefficients"], error["total"]))
            expected, previous_value = right, right_value
        if expected != RIGHT:
            raise ValueError("Full [0,16] coverage is missing")
        owned = tuple(runtime)
        object.__setattr__(self, "_runtime", owned)
        object.__setattr__(self, "_ends", tuple(row[1] for row in owned))
        object.__setattr__(self, "_budget", budget)

    def evaluate(self, value, *, saturated=False):
        if type(saturated) is not bool:
            raise ValueError("Saturation flag must be Boolean")
        x = real64(value)
        if x < 0 or (x > 16 and not saturated):
            raise ValueError("State outside the declared field domain")
        if self._budget is not None:
            self._budget.tick("float_evaluations")
        index = len(self._runtime) - 1 if x >= 16 else bisect.bisect_right(self._ends, x)
        left, right, left_value, right_value, coefficients, error = self._runtime[index]
        if x > 16:
            answer, region = right_value, "fixed_constant_saturation"
        else:
            t = (x - left) / (right - left)
            q = 0.
            for coefficient in reversed(coefficients):
                q = q * t + coefficient
            one_minus_t = 1. - t
            answer = (one_minus_t * left_value + t * right_value) + t * one_minus_t * q
            region = "compiled_interval"
        if type(answer) is not float or not math.isfinite(answer):
            raise ArithmeticError("Compiled field must return a finite native binary64 value")
        return {"value": answer, "cell": index, "region": region,
                "uniform_absolute_error_bound": str(error),
                "uniform_absolute_error_upper": math.nextafter(float(error), math.inf)}
