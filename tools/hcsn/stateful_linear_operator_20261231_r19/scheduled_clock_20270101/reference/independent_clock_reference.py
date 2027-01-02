"""Independent fixed-panel reference; no candidate imports or adaptive quadrature.

The nonconstant branch implements the published renewal equations separately.
The constant branch calls an unchanged, manifest-bound R19 v4 dependency.
Importing this file performs no model or quadrature evaluation.
"""
from bisect import bisect_right
from fractions import Fraction
import math
import numpy as np


ORDERS = (48, 96)
MAX_EVENTS = 8
MAX_QUADRATURE_NODES = 1_000_000
MAX_EVENT_CACHE = 200_000


def scalar(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a finite real scalar")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(name + " must be finite")
    return value


class Clock:
    """Exact differences of the supplied binary64 times, then relative queries."""
    def __init__(self, case, counters):
        start = Fraction(scalar(case["start"], "start"))
        starts = [Fraction(scalar(x, "breakpoint")) for x in case["starts"]]
        self.rates = [Fraction(scalar(x, "rate")) for x in case["rates"]]
        if not starts or len(starts) != len(self.rates):
            raise ValueError("one positive rate per nonempty breakpoint list required")
        if starts[0] > start or any(a >= b for a, b in zip(starts, starts[1:])):
            raise ValueError("strictly ordered schedule must cover the initial time")
        if any(x <= 0 for x in self.rates):
            raise ValueError("clock rates must be positive")
        self.breaks = [x - start for x in starts]
        self.counters = counters

    def speed(self, elapsed):
        return float(self.rates[bisect_right(self.breaks, Fraction(elapsed)) - 1])

    def area(self, left, right):
        self.counters["clock_integrals"] += 1
        left, right = Fraction(left), Fraction(right)
        if not 0 <= left <= right:
            raise ValueError("invalid relative clock interval")
        points = [left] + [x for x in self.breaks if left < x < right] + [right]
        result = sum((b - a) * self.rates[bisect_right(self.breaks, a) - 1]
                     for a, b in zip(points, points[1:]))
        result = float(result)
        if not math.isfinite(result):
            raise ArithmeticError("operational time is not representable")
        return result


class FixedQuadrature:
    def __init__(self, case, order):
        if type(order) is not int or order not in ORDERS:
            raise ValueError("only the frozen 48/96 point rules are admitted")
        self.order, self.grid = order, None
        self.counters = dict(quadrature_calls=0, quadrature_segments=0,
                             quadrature_nodes=0, event_calls=0, event_cache_hits=0,
                             cdf_calls=0, first_density_calls=0,
                             killed_density_calls=0, clock_integrals=0)
        self.clock = Clock(case, self.counters)
        self.beta = scalar(case["beta"], "beta")
        self.D = scalar(case["diffusion"], "diffusion")
        self.a = scalar(case["reset"], "reset")
        self.h = scalar(case["refractory"], "refractory")
        self.time = scalar(case["time"], "time")
        coordinate = scalar(case["coordinate"], "coordinate")
        if min(self.D, self.a, self.h) <= 0 or self.time < 0:
            raise ValueError("D, a, h positive and duration nonnegative required")
        self.atoms = []
        if case["kind"] == "active" and coordinate > 0:
            self.sigma, self.x = 0.0, coordinate
            if self.time == 0:
                self.atoms = [dict(kind="active", coordinate=coordinate, mass=1.0)]
        elif case["kind"] == "refractory" and 0 <= coordinate < self.h:
            self.sigma, self.x = self.h - coordinate, self.a
            if self.time < self.sigma:
                age = coordinate + self.time
                if age >= self.h:
                    raise ArithmeticError("the physical age is not representable")
                self.atoms = [dict(kind="refractory", coordinate=age, mass=1.0)]
            elif self.time == self.sigma:
                self.atoms = [dict(kind="active", coordinate=self.a, mass=1.0)]
        else:
            raise ValueError("invalid active/refractory initial coordinate")
        duration = Fraction(self.time) - Fraction(self.sigma)
        self.number = 0 if self.atoms else 1 + duration // Fraction(self.h)
        if self.number > MAX_EVENTS:
            raise ValueError("complete event expansion exceeds the fixed budget")
        shifts = range(-MAX_EVENTS, MAX_EVENTS + 1)
        self.cuts = sorted({float(b + j * Fraction(self.h))
                            for b in self.clock.breaks + [Fraction(self.sigma)]
                            for j in shifts if 0 < b + j * Fraction(self.h) < self.time})
        self.event_cache, self.tail_cache = {}, {}

    def cdf(self, x, v):
        self.counters["cdf_calls"] += 1
        if v <= 0:
            return 0.0
        sigma = math.sqrt(2 * self.D * v)
        normal = lambda z: 0.5 * math.erfc(-z / math.sqrt(2))
        result = normal((self.beta * v - x) / sigma)
        result += math.exp(self.beta * x / self.D) * normal((-self.beta * v - x) / sigma)
        if not math.isfinite(result):
            raise ArithmeticError("nonfinite independent first-passage CDF")
        return result

    def first_density(self, x, v):
        self.counters["first_density_calls"] += 1
        if v <= 0:
            return 0.0
        return math.exp(math.log(x) - 0.5 * math.log(4 * math.pi * self.D)
                        - 1.5 * math.log(v) - (x - self.beta * v) ** 2 / (4 * self.D * v))

    def killed_density(self, x, y, v):
        self.counters["killed_density_calls"] += 1
        if v <= 0 or y == 0:
            return 0.0
        return (math.exp(-(y - x + self.beta * v) ** 2 / (4 * self.D * v))
                / math.sqrt(4 * math.pi * self.D * v)
                * -math.expm1(-x * y / (self.D * v)))

    def integrate(self, function, lower, upper, extra=()):
        self.counters["quadrature_calls"] += 1
        if upper <= lower:
            return 0.0
        if self.grid is None:
            nodes, weights = np.polynomial.legendre.leggauss(self.order)
            self.grid = [(math.sin(math.pi * (float(x) + 1) / 4) ** 2,
                          float(w) * math.pi / 4 * math.cos(math.pi * float(x) / 2))
                         for x, w in zip(nodes, weights)]
        cuts = [lower] + sorted({x for x in self.cuts + list(extra)
                                 if lower < x < upper}) + [upper]
        parts = []
        for left, right in zip(cuts, cuts[1:]):
            self.counters["quadrature_segments"] += 1
            values = []
            for x, weight in self.grid:
                self.counters["quadrature_nodes"] += 1
                if self.counters["quadrature_nodes"] > MAX_QUADRATURE_NODES:
                    raise ValueError("fixed quadrature node budget exceeded; no truncated result")
                point = left + (right - left) * x
                if not left < point < right:
                    raise ArithmeticError("interior quadrature node collapsed onto an endpoint")
                value = function(point)
                if not math.isfinite(value):
                    raise ArithmeticError("nonfinite quadrature integrand")
                values.append(weight * value)
            parts.append((right - left) * math.fsum(values))
        return math.fsum(parts)

    def event_density(self, number, time):
        self.counters["event_calls"] += 1
        if type(number) is not int or number < 1 or not 0 <= time <= self.time:
            raise ValueError("invalid event number or elapsed query time")
        if self.atoms or number > self.number or time <= self.sigma + (number - 1) * self.h:
            return 0.0
        key = (number, time)
        if key in self.event_cache:
            self.counters["event_cache_hits"] += 1
            return self.event_cache[key]
        rate = self.clock.speed(time)
        if number == 1:
            value = rate * self.first_density(self.x, self.clock.area(self.sigma, time))
        else:
            value = rate * self.integrate(
                lambda u: self.event_density(number - 1, u)
                * self.first_density(self.a, self.clock.area(u + self.h, time)),
                self.sigma + (number - 2) * self.h, time - self.h)
        if len(self.event_cache) >= MAX_EVENT_CACHE:
            raise ValueError("event cache budget exceeded; no truncated result")
        self.event_cache[key] = value
        return value

    def total_density(self, time):
        return math.fsum(self.event_density(n, time) for n in range(1, self.number + 1))

    def event_window(self, number, lower, upper):
        if self.atoms or number > self.number or upper <= lower:
            return 0.0
        if number == 1:
            return (self.cdf(self.x, self.clock.area(self.sigma, upper))
                    - self.cdf(self.x, self.clock.area(self.sigma, lower)))

        def integrand(u):
            value = self.cdf(self.a, self.clock.area(u + self.h, upper))
            if u + self.h < lower:
                value -= self.cdf(self.a, self.clock.area(u + self.h, lower))
            return self.event_density(number - 1, u) * value

        return self.integrate(integrand, self.sigma + (number - 2) * self.h,
                              upper - self.h, (lower - self.h,))

    def count_tail(self, number):
        if type(number) is not int or number < 1:
            raise ValueError("positive event number required")
        if number not in self.tail_cache:
            self.tail_cache[number] = self.event_window(number, self.sigma, self.time)
        return self.tail_cache[number]

    def count_moments(self):
        values = [self.count_tail(n) for n in range(1, self.number + 1)]
        return dict(mean=math.fsum(values), second_moment=math.fsum(
            (2 * n - 1) * v for n, v in enumerate(values, 1)))

    def active_mass(self):
        if self.atoms:
            return float(self.atoms[0]["kind"] == "active")
        value = 1 - self.cdf(self.x, self.clock.area(self.sigma, self.time))
        return value + self.integrate(lambda u: self.total_density(u)
            * (1 - self.cdf(self.a, self.clock.area(u + self.h, self.time))),
            self.sigma, self.time - self.h)

    def age_mass(self):
        if self.atoms:
            return float(self.atoms[0]["kind"] == "refractory")
        lower = max(self.sigma, self.time - self.h)
        return math.fsum(self.event_window(n, lower, self.time)
                         for n in range(1, self.number + 1))

    def active_density(self, y):
        if y < 0:
            raise ValueError("nonnegative active target required")
        if self.atoms or y == 0:
            return 0.0
        value = self.killed_density(self.x, y, self.clock.area(self.sigma, self.time))
        return value + self.integrate(lambda u: self.total_density(u)
            * self.killed_density(self.a, y, self.clock.area(u + self.h, self.time)),
            self.sigma, self.time - self.h)

    def age_density(self, z):
        if not 0 <= z < self.h:
            raise ValueError("age target must be in [0,h)")
        return 0.0 if self.atoms or self.time - z <= self.sigma else self.total_density(self.time - z)


class ConstantReference:
    def __init__(self, case):
        import r19_transient_reference as r19
        self.counters = dict(r19_public_calls=0, event_calls=0, r19_passage_density_calls=0,
                             quadrature_nodes=0, clock_integrals=0)
        self.clock = Clock(case, self.counters)
        if len(set(case["rates"])) != 1:
            raise ValueError("the R19 reference requires one constant rate")
        self.time = scalar(case["time"], "time")
        self.h = scalar(case["refractory"], "refractory")
        self.sigma = 0.0 if case["kind"] == "active" else self.h - case["coordinate"]
        self.model = r19.ConstantClockModel(case["beta"], case["diffusion"],
            1 / case["rates"][0], case["reset"], self.h)
        self.law = r19.TransientLaw(self.model, case["kind"], case["coordinate"],
                                    self.time, max_terms=MAX_EVENTS)
        self.number, self.atoms = self.law.terms, self.law.atoms
        self.r19 = r19

    def __getattr__(self, name):
        if name not in ("active_mass", "age_mass", "count_tail", "count_moments",
                        "active_density", "age_density"):
            raise AttributeError(name)

        def counted(*args):
            self.counters["r19_public_calls"] += 1
            return getattr(self.law, name)(*args)
        return counted

    def event_density(self, number, time):
        self.counters["event_calls"] += 1
        if type(number) is not int or number < 1 or not 0 <= time <= self.time:
            raise ValueError("invalid event number or elapsed query time")
        if self.atoms or number > self.number:
            return 0.0
        duration = time - self.sigma - (number - 1) * self.h
        if duration <= 0:
            return 0.0
        self.counters["r19_passage_density_calls"] += 1
        return self.r19.passage_density(self.model,
            self.law.x + (number - 1) * self.model.reset, duration)


def run_reference(case, order):
    """Return JSON-compatible fields; event rows are number outer, time inner."""
    reference = case["reference"]
    if reference == "r19_constant":
        law = ConstantReference(case)
        method, actual_order = "frozen_r19_v4_gaussian", None
    elif reference in ("legendre", "exact_atoms"):
        law = FixedQuadrature(case, order)
        if reference == "exact_atoms" and not law.atoms:
            raise ValueError("the exact-atoms case must be deterministic")
        method = "fixed_piecewise_sin_squared_legendre" if reference == "legendre" else "exact_atoms"
        actual_order = order if reference == "legendre" else None
    else:
        raise ValueError("unknown frozen reference method")
    targets = case["targets"]
    result = dict(id=case["id"], method=method, quadrature_order=actual_order,
        complete_event_bound=law.number, atoms=[dict(atom) for atom in law.atoms],
        active_mass=law.active_mass(), age_mass=law.age_mass(),
        tails=[dict(number=n, value=law.count_tail(n)) for n in targets["tail_numbers"]],
        moments=law.count_moments(),
        active_density=[dict(y=y, value=law.active_density(y)) for y in targets["active"]],
        age_density=[dict(z=z, value=law.age_density(z)) for z in targets["age"]],
        event_density=[dict(number=n, time=t, value=law.event_density(n, t))
                       for n in targets["tail_numbers"] for t in targets["event_times"]])
    result["total_operational_time"] = law.clock.area(0.0, law.time)
    result["first_activity_operational_time"] = (
        0.0 if law.time <= law.sigma else law.clock.area(law.sigma, law.time))
    result["counters"] = dict(law.counters)
    if isinstance(law, FixedQuadrature):
        result["counters"]["event_cache_entries"] = len(law.event_cache)
    return result
