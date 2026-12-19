"""Strict positive-row interface for the fixed ideal-real teacher profile.

Only the externally pinned strict_intervals implementation supplies elementary
functions. No actor, simulator, random source, Float64 dynamics or quadrature is
called. Public payoff-weighted M values are NEVER treated as probabilities.
"""
from decimal import Decimal
from fractions import Fraction
import math
import time

from strict_intervals import (
    Interval, scalar, from_bounds, exp, ln, sqrt, normal_cdf_details,
)

B = Fraction(39, 40)
EPS = Fraction(1, 1000000)
ETA = Fraction(7, 10)
MESH = (EPS, B / 2, B, 3 * B / 2, 2 * B, 3 * B, 5 * B, 8 * B,
        Fraction(15), Fraction(29))
BINS = tuple(zip(MESH[:-1], MESH[1:]))
FIRST_BINS = tuple(pair for pair in BINS if pair[1] <= 15)
MAX_CDF_CALLS = 12208
MAX_ROWS = 160
MAX_TAYLOR_SUMMED_TERMS = 4712288


def packed(value):
    return [str(value.lo), str(value.hi)]


def clipped(value, lower=0, upper=1):
    left = max(value.lo, scalar(lower).lo)
    right = min(value.hi, scalar(upper).hi)
    if left > right:
        raise ArithmeticError("empty proved-domain intersection")
    return Interval(left, right)


def total(values):
    answer = scalar(0)
    for value in values:
        answer = answer + value
    return answer


def sigmoid(value):
    return 1 / (1 + exp(-value))


def tanh(value):
    return clipped(2 * sigmoid(2 * value) - 1, -1, 1)


class Work:
    def __init__(self, deadline):
        if type(deadline) is not float or not math.isfinite(deadline):
            raise ValueError("finite monotonic deadline required")
        self.deadline = deadline
        self.cdf_calls = self.rows = self.summed_terms = 0
        self.cdf_endpoint_branches = {}

    def check(self):
        if time.monotonic() > self.deadline:
            raise TimeoutError("fixed whole-phase deadline reached")

    def new_row(self):
        self.check()
        if self.rows >= MAX_ROWS:
            raise ArithmeticError("fixed physical-row count exceeded")
        self.rows += 1

    def cdf(self, argument):
        self.check()
        if self.cdf_calls >= MAX_CDF_CALLS:
            raise ArithmeticError("fixed CDF interval-call budget exceeded")
        self.cdf_calls += 1
        value, metadata = normal_cdf_details(argument)
        endpoints = metadata["endpoints"]
        if len(endpoints) > 2:
            raise ArithmeticError("unexpected CDF endpoint count")
        for entry in endpoints:
            terms = entry["summed_terms"]
            if type(terms) is not int or not 0 <= terms <= 193:
                raise ArithmeticError("unexpected CDF series work")
            remainder = Decimal(entry["remainder_upper"])
            if not remainder.is_finite() or remainder < 0:
                raise ArithmeticError("invalid primitive remainder")
            self.summed_terms += terms
            key = entry["branch"] + ":" + str(entry["degree"])
            previous = self.cdf_endpoint_branches.setdefault(
                key, {"endpoints": 0, "summed_terms": 0, "max_remainder_upper": "0"})
            previous["endpoints"] += 1
            previous["summed_terms"] += terms
            previous["max_remainder_upper"] = str(
                max(Decimal(previous["max_remainder_upper"]), remainder))
        if self.summed_terms > MAX_TAYLOR_SUMMED_TERMS:
            raise ArithmeticError("fixed Taylor sum-term budget exceeded")
        return value


def positive_row(probabilities, values, mass):
    """Exact boxed-row LP followed by one outward conversion.

    The p coordinates are unweighted transition probabilities; their tail is
    1-sum(p). Box and retained-mass constraints are an outer feasible set.
    """
    if len(probabilities) != len(values) or not probabilities:
        raise ValueError("nonempty matched row required")
    lows = [Fraction(p.lo) for p in probabilities]
    highs = [Fraction(p.hi) for p in probabilities]
    if any(not 0 <= lo <= hi <= 1 for lo, hi in zip(lows, highs)):
        raise ArithmeticError("invalid probability box")
    if not 0 <= mass.lo <= mass.hi <= 1:
        raise ArithmeticError("invalid retained mass")
    if any(not 0 <= v.lo <= v.hi for v in values):
        raise ArithmeticError("positive child enclosure required")
    base = sum(lows, Fraction(0))
    capacity = sum(highs, Fraction(0))
    minimum = max(Fraction(mass.lo), base)
    maximum = min(Fraction(mass.hi), capacity)
    if minimum > maximum:
        raise ArithmeticError("infeasible probability boxes and total mass")

    def optimize(weights, wanted, reverse):
        answer = sum((p * w for p, w in zip(lows, weights)), Fraction(0))
        remaining = wanted - base
        for index in sorted(range(len(weights)), key=lambda i: (weights[i], i),
                            reverse=reverse):
            addition = min(remaining, highs[index] - lows[index])
            answer += addition * weights[index]
            remaining -= addition
        if remaining != 0:
            raise ArithmeticError("unallocated exact row mass")
        return answer

    lower = optimize([Fraction(v.lo) for v in values], minimum, False)
    upper = optimize([Fraction(v.hi) for v in values], maximum, True)
    return from_bounds(lower, upper)


def payoff_weights():
    base = sigmoid(scalar(-2))
    target, wrong = [], []
    for n in range(1, 8):
        output = sigmoid(4 * tanh(scalar(n)) - 2)
        advantage = ((1 - base) * (1 - base) - (1 - output) * (1 - output)) / 4
        harm = (output * output - base * base) / 4
        target.append(exp(-scalar(ETA) * advantage))
        wrong.append(exp(scalar(ETA) * harm))
    return {"plus_target": target, "plus_wrong": wrong}


def cache_offsets(full):
    c_args, d_args = set(), set()
    if full:
        for endpoint in MESH:
            for n in range(8):
                if n == 0 or endpoint <= B:
                    c_args.add(endpoint + n * B)
                    d_args.add(endpoint - n * B)
                if n >= 1 and endpoint >= B:
                    c_args.add(endpoint + n * B)
                    c_args.add(endpoint + (n - 2) * B)
    for n in range(8):
        c_args.add(n * B)
        d_args.add(-n * B)
    return tuple(("C", x) for x in sorted(c_args)) + tuple(("D", x) for x in sorted(d_args))


class KernelRow:
    def __init__(self, gap, encoded, weights, work, *, full):
        work.new_row()
        self.gap, self.work, self.full = gap, work, full
        voltage = scalar(B) - gap
        self.mu = scalar(Fraction(3, 10)) * tanh(
            scalar(Fraction(1, 20)) * voltage + scalar(Fraction(3, 100)) * encoded[0])
        self.sigma = scalar(Fraction(13, 20)) + scalar(Fraction(3, 100)) * sigmoid(
            scalar(Fraction(1, 10)) * encoded[1])
        self.duration = scalar(Fraction(4, 5)) + scalar(Fraction(1, 20)) * sigmoid(
            scalar(Fraction(1, 20)) * voltage)
        self.q = self.sigma * self.sigma * self.duration
        self.m = self.mu * self.duration
        self.s = sqrt(self.q)
        if not 0 < gap.lo <= gap.hi or self.q.lo <= 0:
            raise ArithmeticError("invalid physical interval domain")
        self.images = tuple(exp(2 * self.m * (gap + n * B) / self.q) for n in range(8))
        self.cdf_cache = {}
        for family, offset in cache_offsets(full):
            argument = (scalar(offset) + (gap if family == "C" else -gap) + self.m) / self.s
            value = work.cdf(argument)
            self.cdf_cache[(family, offset)] = (argument, value)
        first_passage = [clipped(self.cdf("D", -n * B)
                          + self.images[n] * (1 - self.cdf("C", n * B))) for n in range(8)]
        probabilities = [clipped(1 - first_passage[0])]
        probabilities.extend(clipped(first_passage[n - 1] - first_passage[n])
                             for n in range(1, 8))
        self.counts = probabilities
        plus_mass = clipped(first_passage[0] - first_passage[7])
        self.marginals = {"zero": probabilities[0]}
        for name, values in weights.items():
            self.marginals[name] = positive_row(probabilities[1:], values, plus_mass)
        self.group_bins_cache = {}
        self.group_mass_cache = {}

    def cdf(self, family, offset):
        try:
            return self.cdf_cache[(family, Fraction(offset))][1]
        except KeyError as error:
            raise ArithmeticError("unplanned CDF request") from error

    def bin_mass(self, n, left, right):
        if not self.full or not EPS <= left < right <= 29:
            raise ValueError("fixed full-row bin domain required")
        if n and left < B < right:
            return clipped(self.bin_mass(n, left, B) + self.bin_mass(n, B, right))
        second = self.images[n] * (
            self.cdf("C", right + n * B) - self.cdf("C", left + n * B))
        if n == 0 or right <= B:
            first = self.cdf("D", right - n * B) - self.cdf("D", left - n * B)
        else:
            first = self.images[n - 1] * (
                self.cdf("C", right + (n - 2) * B) - self.cdf("C", left + (n - 2) * B))
        return clipped(first - second)

    def group_bins(self, rho, upper):
        key = rho, upper
        if key not in self.group_bins_cache:
            ns = (0,) if rho == 0 else range(1, 8)
            bins = FIRST_BINS if upper == 15 else BINS if upper == 29 else ()
            if rho not in (0, 1) or not bins:
                raise ValueError("fixed count group and endpoint required")
            self.group_bins_cache[key] = [
                clipped(total(self.bin_mass(n, left, right) for n in ns))
                for left, right in bins]
        return self.group_bins_cache[key]

    def group_mass(self, rho, upper):
        key = rho, upper
        if key not in self.group_mass_cache:
            if rho not in (0, 1) or upper not in (15, 29):
                raise ValueError("fixed count group and endpoint required")
            ns = (0,) if rho == 0 else range(1, 8)
            self.group_mass_cache[key] = clipped(total(
                self.bin_mass(n, EPS, Fraction(upper)) for n in ns))
        return self.group_mass_cache[key]

    def audit(self):
        return {
            "gap": packed(self.gap), "mu": packed(self.mu), "sigma": packed(self.sigma),
            "duration": packed(self.duration), "q": packed(self.q), "m": packed(self.m),
            "count_probabilities": [packed(x) for x in self.counts],
            "weighted_marginals": {k: packed(v) for k, v in self.marginals.items()},
            "cdf": [[family, str(offset), packed(argument), packed(value)]
                    for (family, offset), (argument, value) in sorted(self.cdf_cache.items())],
            "bin_probabilities": {str(key): [packed(x) for x in value]
                                  for key, value in sorted(self.group_bins_cache.items())},
            "retained_group_mass": {str(key): packed(value)
                                    for key, value in sorted(self.group_mass_cache.items())},
        }
