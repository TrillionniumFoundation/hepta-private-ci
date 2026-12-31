"""First-passage/reset renewal means with explicit uniform interval error bounds."""
from decimal import Decimal, InvalidOperation
import math
from numbers import Integral, Real
import time

import mpmath as mp
import numpy as np

LABELS = ("m", "j", "m_x", "m_mu", "m_sigma", "m_t", "j_x", "j_mu", "j_sigma", "j_t")
BOX = {"x_min": ".75", "x_max": "1.25", "mu_max": ".6",
       "sigma_min": ".6", "sigma_max": "1", "t_min": ".2", "t_max": "3"}
CUTOFFS = tuple(range(4, 41, 4))


def real_decimal(value):
    if isinstance(value, (bool, np.bool_)) or np.iscomplexobj(value):
        raise ValueError("Finite real input required")
    try:
        if isinstance(value, Decimal):
            result = value
        elif isinstance(value, str):
            result = Decimal(value)
        elif isinstance(value, Integral):
            result = Decimal(int(value))
        elif isinstance(value, Real):
            result = Decimal.from_float(float(value))
        else:
            raise ValueError("Unsupported numeric input")
    except (InvalidOperation, TypeError, ValueError, OverflowError) as error:
        raise ValueError("Finite real input required") from error
    if not result.is_finite():
        raise ValueError("Finite real input required")
    return str(result)


def point(values):
    try:
        values = np.asarray(values, dtype=object)
    except (TypeError, ValueError) as error:
        raise ValueError("Expected (x, mu, sigma, t)") from error
    if values.shape != (4,):
        raise ValueError("Expected (x, mu, sigma, t)")
    result = tuple(real_decimal(v) for v in values)
    x, mu, sigma, t = map(Decimal, result)
    limits = {name: Decimal(value) for name, value in BOX.items()}
    if not limits["x_min"] <= x <= limits["x_max"]:
        raise ValueError("Reset distance is outside the proved box")
    if mu.copy_abs() > limits["mu_max"]:
        raise ValueError("Drift is outside the proved box")
    if not limits["sigma_min"] <= sigma <= limits["sigma_max"]:
        raise ValueError("Diffusion is outside the proved box")
    if t != 0 and not limits["t_min"] <= t <= limits["t_max"]:
        raise ValueError("Time is outside the proved window")
    return result


class Budget:
    LIMITS = {"interval_terms": 1000, "reference_terms": 30000,
              "quadrature_nodes": 100000, "grid_runs": 9}

    def __init__(self, seconds=180.):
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


def hull(lower, upper):
    if lower > upper:
        raise ArithmeticError("Empty interval")
    return mp.iv.mpf([lower, upper])


def simple_upper(value):
    with mp.workdps(100):
        number = float(mp.mpf(value.b))
    return math.nextafter(number, math.inf)


def cdf_interval(value, depth, budget):
    """Monotone endpoints; central Taylor or adjacent Mills convergents."""
    iv = mp.iv
    h = 1 / iv.sqrt(2 * iv.pi)

    def tail(z):
        fractions = []
        for last in (depth - 1, depth):
            ratio = iv.mpf(0)
            for k in range(last, 0, -1):
                ratio = k / (z + ratio)
                budget.operations["continued_fraction_levels"] += 1
            fractions.append(1 / (z + ratio))
        ratio = hull(min(v.a for v in fractions), max(v.b for v in fractions))
        return h * iv.exp(-z * z / 2) * ratio

    def endpoint(z):
        budget.operations["cdf_endpoints"] += 1
        if z.b <= -4:
            return tail(-z)
        if z.a >= 4:
            return 1 - tail(z)
        total, term = iv.mpf(0), z
        for k in range(160):
            total += term / (2 * k + 1)
            term *= -z * z / (2 * (k + 1))
        budget.operations["taylor_terms"] += 160
        remainder = (h * abs(term) / 321).b
        return iv.mpf(".5") + h * total + hull(-remainder, remainder)

    lower, upper = endpoint(value.a), endpoint(value.b)
    return hull(max(iv.mpf(0), lower.a), min(iv.mpf(1), upper.b))


def tail_bounds(cutoff):
    """Uniform over BOX; exact decimal constants and outward arithmetic."""
    iv = mp.iv
    b = {name: iv.mpf(value) for name, value in BOX.items()}
    xmin, xmax, sigmin = b["x_min"], b["x_max"], b["sigma_min"]
    drift, tau, final = b["mu_max"], b["t_min"], b["t_max"]
    alpha = xmin ** 2 / (2 * b["sigma_max"] ** 2 * final)
    beta, level = drift * final / xmin, cutoff + 1
    distance = level - beta
    if distance.a <= 0:
        raise ValueError("Cutoff does not establish the Gaussian tail region")
    ratio = iv.exp(-alpha * (2 * distance + 1))
    if ratio.b >= 1:
        raise ValueError("Geometric ratio is not strictly below one")
    moments = (1 / (1 - ratio), ratio / (1 - ratio) ** 2,
               ratio * (1 + ratio) / (1 - ratio) ** 3,
               ratio * (1 + 4 * ratio + ratio ** 2) / (1 - ratio) ** 4)
    leading = iv.exp(-alpha * distance ** 2)
    q = [leading * sum(math.comb(p, k) * level ** (p-k) * moments[k]
                       for k in range(p + 1)) for p in range(4)]
    h = 1 / iv.sqrt(2 * iv.pi)
    c = xmax * h / (sigmin * tau * iv.sqrt(tau))
    d = drift * final
    bounds = [
        2 * q[0], c * q[1],
        (2 * h / (sigmin * iv.sqrt(tau)) + 4 * drift / sigmin ** 2) * q[1],
        4 * xmax / sigmin ** 2 * q[1],
        (2 * xmax * h / (sigmin ** 2 * iv.sqrt(tau)) + 8 * drift * xmax / sigmin ** 3) * q[1],
        c * q[1],
        c * (q[1] / xmin + d * q[2] / (sigmin ** 2 * tau) + xmax * q[3] / (sigmin ** 2 * tau)),
        c * (d * q[1] + xmax * q[2]) / sigmin ** 2,
        c * ((1 / sigmin + d ** 2 / (sigmin ** 3 * tau)) * q[1]
             + 2 * xmax * d * q[2] / (sigmin ** 3 * tau)
             + xmax ** 2 * q[3] / (sigmin ** 3 * tau)),
        c * ((3 / (2 * tau) + drift ** 2 / (2 * sigmin ** 2)) * q[1]
             + xmax ** 2 * q[3] / (2 * sigmin ** 2 * tau ** 2)),
    ]
    return [value.b for value in bounds]


def term(values, n, depth, budget):
    iv = mp.iv
    x, mu, sigma, t = values
    a, root_t = n * x, iv.sqrt(t)
    dplus, dminus = (a + mu * t) / (sigma * root_t), (a - mu * t) / (sigma * root_t)
    h = iv.exp(-dplus ** 2 / 2) / iv.sqrt(2 * iv.pi)
    b = iv.exp(-2 * mu * a / sigma ** 2) * cdf_interval(-dminus, depth, budget)
    total = cdf_interval(-dplus, depth, budget) + b
    total = hull(max(iv.mpf(0), total.a), min(iv.mpf(1), total.b))
    density = a * h / (sigma * t * root_t)
    f_x = n * (-2 * h / (sigma * root_t) - 2 * mu * b / sigma ** 2)
    f_mu = -2 * a * b / sigma ** 2
    f_sigma = 2 * a * h / (sigma ** 2 * root_t) + 4 * mu * a * b / sigma ** 3
    j_x = density * (1 / x - n * (a + mu * t) / (sigma ** 2 * t))
    j_mu = -density * (a + mu * t) / sigma ** 2
    j_sigma = density * (-1 / sigma + (a + mu * t) ** 2 / (sigma ** 3 * t))
    j_t = density * (-3 / (2 * t) + a ** 2 / (2 * sigma ** 2 * t ** 2) - mu ** 2 / (2 * sigma ** 2))
    return (total, density, f_x, f_mu, f_sigma, density, j_x, j_mu, j_sigma, j_t)


class RenewalOperator:
    def __init__(self, budget=None, cf_depth=64):
        if isinstance(cf_depth, bool) or not isinstance(cf_depth, Integral) or not 1 <= cf_depth <= 64:
            raise ValueError("Continued fraction depth must be an integer from 1 to 64")
        self.budget = Budget() if budget is None else budget
        self.cf_depth = int(cf_depth)
        mp.iv.dps = 80
        self.tail_cache = {}

    def tails(self, cutoff):
        if cutoff not in self.tail_cache:
            self.tail_cache[cutoff] = tail_bounds(cutoff)
        return self.tail_cache[cutoff]

    def evaluate(self, parameters, *, tolerance="1e-12", cutoff=None):
        parameters = point(parameters)
        tolerance = real_decimal(tolerance)
        if Decimal(tolerance) <= 0:
            raise ValueError("Positive finite tolerance required")
        if cutoff is not None and (isinstance(cutoff, bool) or not isinstance(cutoff, Integral) or not 4 <= cutoff <= 40):
            raise ValueError("Cutoff must be an integer from 4 to 40")
        started = time.perf_counter()
        before = dict(self.budget.counts)
        trial_rows = []
        if Decimal(parameters[3]) == 0:
            return {"status": "accepted", "parameters": list(parameters), "cutoff": 0,
                    "outputs": {name: 0. for name in LABELS},
                    "enclosures": {name: "[0.0, 0.0]" for name in LABELS},
                    "absolute_error_upper": {name: 0. for name in LABELS},
                    "tail_upper": {name: "0" for name in LABELS},
                    "new_interval_terms": 0, "seconds": time.perf_counter() - started}
        for candidate in CUTOFFS if cutoff is None else (int(cutoff),):
            tails = self.tails(candidate)
            passed = max(tails) <= (mp.iv.mpf(tolerance) / 8).a
            trial_rows.append({"cutoff": candidate, "maximum_uniform_tail": str(max(tails)),
                               "tail_below_tolerance_eighth": bool(passed)})
            selected = candidate
            if passed or cutoff is not None:
                break
        values = tuple(mp.iv.mpf(v) for v in parameters)
        sums = [mp.iv.mpf(0) for _ in LABELS]
        for n in range(1, selected + 1):
            self.budget.tick("interval_terms")
            sums = [old + value for old, value in zip(sums, term(values, n, self.cf_depth, self.budget))]
        enclosures, outputs, errors, strict_errors = {}, {}, {}, []
        for index, (name, partial, bound) in enumerate(zip(LABELS, sums, tails)):
            remainder = hull(mp.iv.mpf(0) if index in (0, 1, 5) else -bound, bound)
            enclosure = partial + remainder
            with mp.workdps(100):
                value = float((mp.mpf(enclosure.a) + mp.mpf(enclosure.b)) / 2)
            if not math.isfinite(value):
                raise ArithmeticError("Returned binary64 value is not finite")
            error = abs(mp.iv.mpf(value) - enclosure).b
            enclosures[name], outputs[name] = str(enclosure), value
            errors[name] = simple_upper(error)
            strict_errors.append(error)
        accepted = max(strict_errors) <= mp.iv.mpf(tolerance).a
        return {"status": "accepted" if accepted else "precision_not_met",
                "parameters": list(parameters), "cutoff": selected, "tolerance": tolerance,
                "outputs": outputs, "enclosures": enclosures, "absolute_error_upper": errors,
                "tail_upper": {name: str(value) for name, value in zip(LABELS, tails)},
                "cutoff_trials": trial_rows, "continued_fraction_depth": self.cf_depth,
                "new_interval_terms": self.budget.counts["interval_terms"] - before["interval_terms"],
                "seconds": time.perf_counter() - started}
