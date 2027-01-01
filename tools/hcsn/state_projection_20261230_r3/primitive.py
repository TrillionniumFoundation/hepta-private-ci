"""Strict fixed-domain Gaussian and first-passage interval primitives.

No old refractory oracle is called. Matrix/qualification work is lazy.
"""
from contextlib import contextmanager
from fractions import Fraction
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import time

import mpmath as mp

DEPENDENCY_COMMIT = "5373573ab37386da3967b650334ffb94bc0515f1"
DEPENDENCY_SHA = {
    "coefficients.py": "7341ce96a37a467c6812dabec7d6970cec450bc67286878223e0b4e4b40f1bdf",
    "COEFFICIENTS.json": "06b5bdcf59cdf32beabce1785dadaa282a6f0a3b1623ebd657de81e26e1298bc",
}
MU_VALUES = (Fraction(-1, 5), Fraction(0), Fraction(1, 5))
SIGMA, RESET, REFRACTORY, TMAX = (Fraction(4, 5), Fraction(17, 20),
                                 Fraction(1, 5), Fraction(6, 5))
MIN_TIME, MAX_DISTANCE = Fraction(1, 40), Fraction(33, 4)


class Budget:
    def __init__(self, seconds=180., gaussian_limit=400000):
        if seconds != 180. or gaussian_limit != 400000:
            raise ValueError("Only the frozen time/request budget is admitted")
        self.started = time.perf_counter()
        self.seconds, self.limit = seconds, gaussian_limit
        self.events, self.counts = [], {}
        self.blocked = 0

    @contextmanager
    def scope(self, kind, **metadata):
        event = {"id": len(self.events), "kind": kind, "status": "started",
                 "started_seconds": time.perf_counter()-self.started, **metadata}
        self.events.append(event)
        if ((kind == "gaussian" and self.counts.get(kind, 0) >= self.limit)
                or time.perf_counter()-self.started >= self.seconds):
            self.blocked += 1
            event.update(status="rejected_before_work", error="Frozen budget exhausted")
            raise TimeoutError("Frozen budget exhausted; no extra work admitted")
        self.counts[kind] = self.counts.get(kind, 0)+1
        begin = time.perf_counter()
        try:
            yield event
            event["status"] = "completed"
        except Exception as error:
            event.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            event["seconds"] = time.perf_counter()-begin

    def receipt(self):
        return {"counts": dict(self.counts), "blocked_before_work": self.blocked,
                "elapsed_seconds": time.perf_counter()-self.started,
                "limit_seconds": self.seconds, "gaussian_limit": self.limit}


def ends(interval):
    return mp.mpf(interval._mpi_[0]), mp.mpf(interval._mpi_[1])


def fraction_interval(value):
    if not isinstance(value, Fraction):
        raise ValueError("Declared exact rational required")
    return mp.iv.mpf(value.numerator)/value.denominator


def outward_float(value, upward):
    number = float(value)
    if not math.isfinite(number):
        raise ArithmeticError("Nonfinite interval endpoint")
    represented = mp.mpf(number)
    if (upward and represented < value) or (not upward and represented > value):
        number = math.nextafter(number, math.inf if upward else -math.inf)
    return number


def float_bounds(interval):
    lo, hi = ends(interval)
    if not mp.isfinite(lo) or not mp.isfinite(hi) or lo > hi:
        raise ArithmeticError("Invalid interval")
    return outward_float(lo, False), outward_float(hi, True)


def probability_interval(value):
    lo, hi = ends(value)
    lo, hi = max(mp.mpf(0), lo), min(mp.mpf(1), hi)
    if lo > hi:
        raise ArithmeticError("Probability interval misses [0,1]")
    return mp.iv.mpf([lo, hi])


class Gaussian:
    def __init__(self, budget):
        self.budget = budget
        mp.mp.dps, mp.iv.dps = 90, 80
        root = Path(__file__).resolve().parent.parent/"hia_gaussian_fixed_20261230_r2"
        raw = {}
        for name, expected in DEPENDENCY_SHA.items():
            raw[name] = (root/name).read_bytes()
            if hashlib.sha256(raw[name]).hexdigest() != expected:
                raise ValueError("Frozen Gaussian dependency identity: "+name)
        spec = importlib.util.spec_from_file_location("state_projection_fixed_gaussian", root/"coefficients.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.point = module.evaluate
        self.table = json.loads(raw["COEFFICIENTS.json"])
        self.absolute_bound = mp.iv.mpf(self.table["cdf_uniform_absolute_bound"])
        self.cache = {}
        self.point_evaluations = self.mills_evaluations = self.cache_hits = 0

    def cdf(self, argument):
        with self.budget.scope("gaussian") as event:
            low, high = ends(argument)
            event["argument_f64_enclosure"] = list(float_bounds(argument))
            if (not mp.isfinite(low) or not mp.isfinite(high)
                    or low > high or low < -128 or high > 128):
                raise ValueError("New Gaussian interval domain is [-128,128]")
            if low > 8 or high < -8:
                endpoint = low if low > 8 else -high
                positive = mp.iv.mpf(endpoint)
                tail = mp.iv.exp(-positive*positive/2)/(positive*mp.iv.sqrt(2*mp.iv.pi))
                tail_high = ends(tail)[1]
                enclosure = mp.iv.mpf([0, tail_high])
                result = mp.iv.mpf(1)-enclosure if low > 8 else enclosure
                self.mills_evaluations += 1
                event["method"] = "Mills positive upper tail, including argument enclosure"
            else:
                # A point evaluator with a proved uniform error, plus Phi' < 1/2.
                midpoint = float((low+high)/2)
                point_x = min(8., max(-8., midpoint))
                key = struct.pack(">d", point_x).hex()
                if key not in self.cache:
                    self.cache[key] = self.point(point_x, self.table)
                    self.point_evaluations += 1
                    event["point_cache_hit"] = False
                else:
                    self.cache_hits += 1
                    event["point_cache_hit"] = True
                radius = abs(argument-mp.iv.mpf(point_x))
                error = self.absolute_bound+radius/2
                result = mp.iv.mpf(self.cache[key])+mp.iv.mpf([-1, 1])*error
                event.update(method="Pinned Q58/Q62 CDF with Lipschitz argument padding",
                             point_f64=point_x)
            result = probability_interval(result)
            event["value_f64_enclosure"] = list(float_bounds(result))
            return result

    def receipt(self):
        return {"pinned_cdf_point_evaluations": self.point_evaluations,
                "mills_evaluations": self.mills_evaluations,
                "point_cache_hits": self.cache_hits,
                "uniform_point_error": self.table["cdf_uniform_absolute_bound"],
                "mp_dps": mp.mp.dps, "iv_dps": mp.iv.dps}


class FirstPassage:
    def __init__(self, mu, gaussian, budget):
        if not isinstance(mu, Fraction) or mu not in MU_VALUES:
            raise ValueError("Only the three frozen exact-rational drifts")
        self.mu, self.gaussian, self.budget = mu, gaussian, budget
        self.f_cache, self.v_cache = {}, {}
        self.sigma = fraction_interval(SIGMA)
        self.drift = fraction_interval(mu)

    def first_cdf(self, distance, duration):
        with self.budget.scope("first_cdf", distance=str(distance),
                               duration=str(duration), mu=str(self.mu)) as event:
            if (not isinstance(distance, Fraction) or not isinstance(duration, Fraction)
                    or not 0 < distance <= MAX_DISTANCE
                    or not (duration == 0 or MIN_TIME <= duration <= TMAX)):
                raise ValueError("New first-passage domain: 0<d<=33/4; t=0 or 1/40<=t<=6/5")
            if duration == 0:
                return mp.iv.mpf(0)
            key = distance, duration
            if key in self.f_cache:
                event["cache_hit"] = True
                return self.f_cache[key]
            event["cache_hit"] = False
            d, t = fraction_interval(distance), fraction_interval(duration)
            scale = self.sigma*mp.iv.sqrt(t)
            plus = (d+self.drift*t)/scale
            minus = (d-self.drift*t)/scale
            value = self.gaussian.cdf(-plus)
            value += mp.iv.exp(-2*self.drift*d/self.sigma**2)*self.gaussian.cdf(-minus)
            value = probability_interval(value)
            self.f_cache[key] = value
            event["enclosure"] = list(float_bounds(value))
            return value

    def value(self, distance, duration, boundary_limit=False):
        with self.budget.scope("count_value", distance=str(distance),
                               duration=str(duration), boundary_limit=boundary_limit) as event:
            if (not isinstance(distance, Fraction) or not isinstance(duration, Fraction)
                    or not 0 <= duration <= TMAX or not 0 <= distance <= 4
                    or (duration/MIN_TIME).denominator != 1
                    or (distance == 0 and not boundary_limit)):
                raise ValueError("Grid time multiple of 1/40 and positive state, or explicit right boundary limit")
            if duration == 0:
                return mp.iv.mpf(0)
            if duration < MIN_TIME:
                raise ValueError("Nonzero panel times are at least 1/40")
            key = distance, duration, boundary_limit
            if key in self.v_cache:
                event["cache_hit"] = True
                return self.v_cache[key]
            event["cache_hit"] = False
            if distance == 0:
                value = mp.iv.mpf(1)
                if duration > REFRACTORY:
                    value += self.value(RESET, duration-REFRACTORY)
            else:
                value, index = mp.iv.mpf(0), 0
                while duration-index*REFRACTORY > 0:
                    value += self.first_cdf(distance+index*RESET, duration-index*REFRACTORY)
                    index += 1
            lo, hi = ends(value)
            maximum = 1+fraction_interval(duration)/fraction_interval(REFRACTORY)
            lo, hi = max(mp.mpf(0), lo), min(ends(maximum)[1], hi)
            if lo > hi:
                raise ArithmeticError("Count enclosure conflicts with the path bound")
            value = mp.iv.mpf([lo, hi])
            self.v_cache[key] = value
            event["enclosure"] = list(float_bounds(value))
            return value
