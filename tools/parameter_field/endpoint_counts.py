"""Merge binary boundary observations and enclose a known phase-family field.

The statistical statement assumes independent Bernoulli observations within
each declared query and one common parameter field. It does not apply to one
deterministic token, unlabelled mixtures of contexts, or reused observations.
All probability and logarithm interval operations below use exact rationals.
"""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import math


@dataclass(frozen=True)
class Interval:
    lower: Fraction
    upper: Fraction

    def __post_init__(self):
        if not isinstance(self.lower, Fraction) or not isinstance(self.upper, Fraction):
            raise ValueError("interval endpoints must be exact Fractions")
        if self.lower > self.upper:
            raise ValueError("reversed interval")

    def float_bounds(self):
        lower, upper = float(self.lower), float(self.upper)
        if not math.isfinite(lower) or not math.isfinite(upper):
            raise ValueError("interval cannot be represented by finite binary64 bounds")
        if Fraction.from_float(lower) > self.lower:
            lower = math.nextafter(lower, -math.inf)
        if Fraction.from_float(upper) < self.upper:
            upper = math.nextafter(upper, math.inf)
        return [lower, upper]


@dataclass(frozen=True)
class Count:
    query: str
    trials: int
    positives: int

    def __post_init__(self):
        if not isinstance(self.query, str) or not self.query or len(self.query) > 96:
            raise ValueError("bounded query identity required")
        if type(self.trials) is not int or not 1 <= self.trials <= 10**12:
            raise ValueError("positive bounded integer trial count required")
        if type(self.positives) is not int or not 0 <= self.positives <= self.trials:
            raise ValueError("invalid positive count")


@dataclass(frozen=True)
class Shard:
    cohort: str
    block: str
    counts: tuple


def merge_counts(shards, *, cohort, query_names):
    """Sum sufficient counts; declared blocks must be disjoint and compatible.

Block identities catch exact duplicate submissions, not falsely relabelled or
statistically dependent data. Independence is an observation-protocol premise.
"""
    names = tuple(query_names)
    if not isinstance(cohort, str) or not cohort or len(cohort) > 128:
        raise ValueError("bounded common cohort identity required")
    if not 1 <= len(names) <= 32 or len(set(names)) != len(names):
        raise ValueError("one to 32 distinct query names required")
    shards = tuple(shards)
    if not 1 <= len(shards) <= 1024:
        raise ValueError("one to 1024 shards required")
    blocks, totals = set(), {name: [0, 0] for name in names}
    for shard in shards:
        if not isinstance(shard, Shard) or shard.cohort != cohort:
            raise ValueError("incompatible observation cohort")
        if (not isinstance(shard.block, str) or not shard.block
                or len(shard.block) > 128 or shard.block in blocks):
            raise ValueError("duplicate or invalid observation block")
        blocks.add(shard.block)
        if (not isinstance(shard.counts, tuple)
                or not all(isinstance(c, Count) for c in shard.counts)
                or len(shard.counts) != len(names)
                or {c.query for c in shard.counts} != set(names)):
            raise ValueError("each shard must report every declared query exactly once")
        for count in shard.counts:
            totals[count.query][0] += count.trials
            totals[count.query][1] += count.positives
    return tuple(Count(name, *totals[name]) for name in names)


def probability_intervals(counts, *, failure_probability=Fraction(1, 100),
                          probability_error=Fraction(0), dyadic_bits=40):
    """Simultaneous conservative Hoeffding intervals, without floating logs.

Choose integer k with 2*m*2**(-k) <= alpha, then a dyadic epsilon satisfying
2*n*epsilon**2 >= k. Since exp(-k) <= 2**(-k), union failure is <= alpha.
probability_error is a separately justified bound between the sampled
consumer probability and the ideal family probability. It is not estimated.
"""
    counts = tuple(counts)
    if (not 1 <= len(counts) <= 32 or not all(isinstance(c, Count) for c in counts)
            or len({c.query for c in counts}) != len(counts)):
        raise ValueError("one to 32 distinct query counts required")
    if not isinstance(failure_probability, Fraction) or not 0 < failure_probability < 1:
        raise ValueError("failure probability must be an exact Fraction in (0,1)")
    if not isinstance(probability_error, Fraction) or not 0 <= probability_error < 1:
        raise ValueError("externally justified nonnegative probability error required")
    if type(dyadic_bits) is not int or not 16 <= dyadic_bits <= 80:
        raise ValueError("dyadic precision must be between 16 and 80")
    k = 0
    while Fraction(2 * len(counts), 2**k) > failure_probability:
        k += 1
        if k > 4096:
            raise ValueError("failure probability exceeds the bounded arithmetic profile")
    scale, result, radii = 2**dyadic_bits, {}, {}
    for count in counts:
        numerator, denominator = k * scale * scale, 2 * count.trials
        required_square = (numerator + denominator - 1) // denominator
        integer_radius = math.isqrt(required_square)
        if integer_radius * integer_radius < required_square:
            integer_radius += 1
        radius = Fraction(integer_radius, scale)
        mean = Fraction(count.positives, count.trials)
        result[count.query] = Interval(max(Fraction(0), mean - radius - probability_error),
                                      min(Fraction(1), mean + radius + probability_error))
        radii[count.query] = radius
    return result, {"exponent_integer": k, "radii": radii,
                    "failure_probability": failure_probability,
                    "probability_error": probability_error}


def _series_log(mantissa, terms):
    y = (mantissa - 1) / (mantissa + 1)
    power, y_squared, partial = y, y * y, Fraction(0)
    for j in range(terms):
        partial += 2 * power / (2 * j + 1)
        power *= y_squared
    tail = 2 * power / ((2 * terms + 1) * (1 - y_squared))
    return Interval(partial, partial + tail)


@lru_cache(maxsize=16)
def _log_two(terms):
    return _series_log(Fraction(2), terms)


def log_interval(value, *, terms=24):
    """Enclose log of a positive rational by range reduction and a power series."""
    if not isinstance(value, Fraction) or value <= 0:
        raise ValueError("positive exact logarithm argument required")
    if type(terms) is not int or not 8 <= terms <= 64:
        raise ValueError("eight to 64 logarithm terms required")
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    mantissa = value / (Fraction(2) ** exponent)
    if mantissa < 1:
        mantissa *= 2
        exponent -= 1
    if not 1 <= mantissa <= 2:
        raise ArithmeticError("logarithm range reduction failed")
    local, log_two = _series_log(mantissa, terms), _log_two(terms)
    if exponent >= 0:
        return Interval(local.lower + exponent * log_two.lower,
                        local.upper + exponent * log_two.upper)
    return Interval(local.lower + exponent * log_two.upper,
                    local.upper + exponent * log_two.lower)


def _divide(interval, positive):
    if positive.lower <= 0:
        raise ValueError("denominator interval includes zero")
    corners = [x / y for x in (interval.lower, interval.upper)
               for y in (positive.lower, positive.upper)]
    return Interval(min(corners), max(corners))


def phase_parameter_region(boxes, *, sensors, anchor, time=Fraction(1, 2),
                           rate_domain=Interval(Fraction(1, 2), Fraction(3, 2))):
    """Enclose a common four-phase field from q(0), q(t), q(2t) intervals.

This is an outer parameter region, not a proof that every member fits all
observations. Phase/decay consistency and real-consumer quality remain gates.
"""
    sensors = tuple(sensors)
    expected = {"a:" + s for s in sensors} | {"forecast:1", "forecast:2"}
    if (not sensors or len(sensors) > 16 or len(set(sensors)) != len(sensors)
            or anchor not in sensors or set(boxes) != expected
            or not all(isinstance(v, Interval) for v in boxes.values())):
        raise ValueError("complete declared phase-family query layout required")
    if not isinstance(time, Fraction) or time <= 0 or rate_domain.lower <= 0:
        raise ValueError("positive known physical time and rate domain required")
    if any(v.lower < 0 or v.upper > 1 for v in boxes.values()):
        raise ValueError("probability intervals must lie in [0,1]")
    half = Fraction(1, 2)
    accuracies = {}
    for sensor in sensors:
        a = boxes["a:" + sensor]
        lower, upper = max(half, a.lower), min(Fraction(1) - Fraction(1, 2**24), a.upper)
        if lower > upper:
            return {"status": "family_intersection_empty", "sensor": sensor}
        accuracies[sensor] = Interval(lower, upper)
    a = accuracies[anchor]
    d = Interval(a.lower - half, a.upper - half)
    if d.lower <= 0:
        return {"status": "unresolved_anchor_signal", "accuracies": accuracies}
    normalized = []
    for name in ("forecast:1", "forecast:2"):
        q = boxes[name]
        normalized.append(_divide(Interval(q.lower - half, q.upper - half), d))
    u, v = normalized
    square_lower = Fraction(0) if u.lower <= 0 <= u.upper else min(u.lower**2, u.upper**2)
    square_upper = max(u.lower**2, u.upper**2)
    z = Interval(2 * square_lower - v.upper, 2 * square_upper - v.lower)
    if z.upper <= 0 or z.lower > 1:
        return {"status": "family_intersection_empty", "z": z}
    if z.lower <= 0:
        return {"status": "unresolved_decay_signal", "z": z, "accuracies": accuracies}
    z_upper = min(Fraction(1), z.upper)
    log_low, log_high = log_interval(z.lower), log_interval(z_upper)
    lower = max(rate_domain.lower, -log_high.upper / (2 * time))
    upper = min(rate_domain.upper, -log_low.lower / (2 * time))
    if lower > upper:
        return {"status": "family_intersection_empty", "z": z}
    return {"status": "outer_parameter_region", "rate": Interval(lower, upper),
            "accuracies": accuracies, "normalized_t": u, "normalized_2t": v, "z": z,
            "joint_reachability_established": False,
            "exact_weight_identification_established": False}
