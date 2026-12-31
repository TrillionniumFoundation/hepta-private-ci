"""Finite refractory first-passage mean/current and six-parameter tangents."""
from decimal import Decimal
from fractions import Fraction
import hashlib
import importlib.util
import math
from numbers import Integral
from pathlib import Path
import time
import mpmath as mp
import numpy as np

BASE_PATH = Path(__file__).resolve().parent.parent / "first_passage_reset_20261230_r2" / "model.py"
BASE_SHA256 = "1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715"
if hashlib.sha256(BASE_PATH.read_bytes()).hexdigest() != BASE_SHA256:
    raise RuntimeError("Frozen single-passage dependency differs")
_spec = importlib.util.spec_from_file_location("hepta_frozen_single_passage", BASE_PATH)
BASE = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BASE)

PARAMETERS = ("x0", "a", "mu", "sigma", "h", "T")
LABELS = ("m", "j", "m_x0", "m_a", "m_mu", "m_sigma", "m_h", "m_T",
          "j_x0", "j_a", "j_mu", "j_sigma", "j_h", "j_T")
BOX = {"x0": (".25", "1.25"), "a": (".5", "1.25"), "mu": ("-.6", ".6"),
       "sigma": (".6", "1"), "h": (".1", ".5"), "T": ("0", "3")}
MAX_K = 30


def point(values):
    try:
        array = np.asarray(values, dtype=object)
    except (TypeError, ValueError) as error:
        raise ValueError("Expected six real parameters") from error
    if array.shape != (6,):
        raise ValueError("Expected shape (6,) in order (x0,a,mu,sigma,h,T)")
    text = tuple(BASE.real_decimal(value) for value in array)
    for name, value in zip(PARAMETERS, text):
        lower, upper = map(Decimal, BOX[name])
        if not lower <= Decimal(value) <= upper:
            raise ValueError(name + " is outside the declared implementation box")
    return text


def rational_interval(value):
    return mp.iv.mpf(value.numerator) / value.denominator


class Budget:
    LIMITS = {"interval_terms": 600, "reference_terms": 15000, "quadrature_nodes": 20000}

    def __init__(self, seconds=120.):
        self.started = time.perf_counter()
        self.seconds = seconds
        self.counts = {name: 0 for name in self.LIMITS}
        self.operations = {"cdf_endpoints": 0, "taylor_terms": 0, "continued_fraction_levels": 0}

    def check(self):
        if time.perf_counter() - self.started > self.seconds:
            raise RuntimeError("Declared time budget exhausted")

    def tick(self, name, count=1):
        self.check()
        if self.counts[name] + count > self.LIMITS[name]:
            raise RuntimeError("Declared call budget exhausted: " + name)
        self.counts[name] += count


class RefractoryOperator:
    def __init__(self, budget=None, cf_depth=64):
        if isinstance(cf_depth, (bool, np.bool_)) or not isinstance(cf_depth, Integral):
            raise ValueError("Continued fraction depth must be an integer")
        if not 1 <= cf_depth <= 64:
            raise ValueError("Continued fraction depth must be in [1,64]")
        self.budget = Budget() if budget is None else budget
        self.cf_depth = int(cf_depth)
        mp.iv.dps = 80

    def evaluate(self, parameters, *, tolerance="1e-12"):
        parameters = point(parameters)
        tolerance = BASE.real_decimal(tolerance)
        if Decimal(tolerance) <= 0:
            raise ValueError("Positive finite tolerance required")
        started = time.perf_counter()
        before = self.budget.counts["interval_terms"]
        x0, a, mu, sigma, delay, final = tuple(Fraction(Decimal(v)) for v in parameters)
        sums = [mp.iv.mpf(0) for _ in LABELS]
        active = []
        for k in range(MAX_K + 1):
            available = final - k * delay
            if available <= 0:
                continue
            self.budget.tick("interval_terms")
            active.append(k)
            values = tuple(rational_interval(v) for v in (x0+k*a, mu, sigma, available))
            v = BASE.term(values, 1, self.cf_depth, self.budget)
            row = (v[0], v[1], v[2], k*v[2], v[3], v[4], -k*v[1], v[1],
                   v[6], k*v[6], v[7], v[8], -k*v[9], v[9])
            sums = [old + new for old, new in zip(sums, row)]
        outputs, enclosures, errors, strict = {}, {}, {}, []
        for name, enclosure in zip(LABELS, sums):
            with mp.workdps(110):
                value = float((mp.mpf(enclosure.a) + mp.mpf(enclosure.b))/2)
            if not math.isfinite(value):
                raise ArithmeticError("Returned binary64 value is not finite")
            error = abs(mp.iv.mpf(value) - enclosure).b
            outputs[name] = value
            enclosures[name] = str(enclosure)
            errors[name] = 0. if error == 0 else BASE.simple_upper(error)
            strict.append(error)
        accepted = max(strict) <= mp.iv.mpf(tolerance).a
        return {"status": "accepted" if accepted else "precision_not_met",
                "parameters": list(parameters), "parameter_order": PARAMETERS,
                "outputs": outputs, "enclosures": enclosures, "absolute_error_upper": errors,
                "tolerance": tolerance, "continued_fraction_depth": self.cf_depth,
                "active_indices": active, "active_terms": len(active), "omitted_tail": "0",
                "new_interval_terms": self.budget.counts["interval_terms"] - before,
                "seconds": time.perf_counter() - started}
