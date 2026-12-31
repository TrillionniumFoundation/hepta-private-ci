"""Outward rational Poisson weights and exact byte-error accounting.

No exponential, Gaussian, trajectory, or scientific work is performed at import.
The finite panel uses rational Taylor bounds, not high-precision point estimates.
"""
from contextlib import contextmanager
from fractions import Fraction as F
import json
import math
import time

DEN = 1 << 48
POISSON_DEN = 1 << 512
UNIT = F(1, 1 << 53)
TINY = F(1, 1 << 1074)
MAX_SECONDS = 180.
LIMITS = {
    "weight_table": 24, "exp_series_term": 1176, "exp_square": 216,
    "poisson_update": 8472, "generator": 6, "generator_row": 1704,
    "power_step": 2112, "power_components": 691968,
    "cdf_query": 240, "weighted_terms": 84720,
    "component_count": 72, "checkpoint": 36,
}
GRID_DATA = {
    "coarse": {"delta": F(1, 8), "intervals": 32, "K": 192,
               "tolerance": F(1, 50)},
    "fine": {"delta": F(1, 16), "intervals": 64, "K": 512,
             "tolerance": F(1, 100)},
}
D, H, RESET, RADIUS = F(8, 25), F(1, 5), F(17, 20), F(4)
TIMES = (F(1, 5), F(3, 5), F(6, 5))
MU_VALUES = (F(-1, 5), F(0), F(1, 5))
DISTANCES = (F(9, 20), F(1, 4), F(5, 4), RESET)
NUMERIC_GATE = F(1, 10**10)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def real_fraction(value):
    if not isinstance(value, F):
        raise ValueError("This frozen panel accepts explicit Fraction coordinates only")
    return value


def dyadic(value):
    value = float(value)
    require(math.isfinite(value), "Finite binary64 value required")
    return F.from_float(value)


def outward(value, up=True):
    value = F(value)
    candidate = float(value)
    require(math.isfinite(candidate), "Finite display required")
    if (up and dyadic(candidate) < value) or (not up and dyadic(candidate) > value):
        candidate = math.nextafter(candidate, math.inf if up else -math.inf)
    return candidate


def wire(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(k): wire(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [wire(v) for v in value]
    return value


def ceil_ratio(numerator, denominator):
    require(denominator > 0, "Positive integer denominator required")
    return -((-numerator)//denominator)


def floor_scaled(value, denominator):
    value = F(value)
    return value.numerator*denominator//value.denominator


def ceil_scaled(value, denominator):
    value = F(value)
    return ceil_ratio(value.numerator*denominator, value.denominator)


def arithmetic_envelope(operations):
    require(type(operations) is int and 0 <= operations < 1 << 52,
            "Admitted arithmetic operation count")
    return (operations*UNIT+operations*TINY)/(1-operations*UNIT)


class Budget:
    def __init__(self, hook=None):
        self.started = time.perf_counter()
        self.hook = hook
        self.counts = {key: 0 for key in LIMITS}
        self.events = []
        self.blocked = []

    def tick(self, kind, amount=1):
        require(kind in LIMITS and type(amount) is int and amount >= 0,
                "Declared operation and nonnegative integer amount")
        elapsed = time.perf_counter()-self.started
        if elapsed > MAX_SECONDS or self.counts[kind]+amount > LIMITS[kind]:
            event = dict(kind=kind, amount=amount, previous=self.counts[kind],
                         elapsed_seconds=elapsed, status="rejected_before_work")
            self.blocked.append(event)
            if self.hook is not None:
                self.hook("budget_rejected", event)
            raise TimeoutError("Frozen time or operation cap")
        self.counts[kind] += amount

    @contextmanager
    def scope(self, kind, **metadata):
        event = dict(index=len(self.events), kind=kind, status="started", **metadata)
        self.events.append(event)
        if self.hook is not None:
            self.hook("started", event)
        began = time.perf_counter()
        try:
            self.tick(kind)
            yield event
            event["status"] = "completed"
        except BaseException as error:
            event.update(status="failed", error_type=type(error).__name__,
                         error=str(error))
            raise
        finally:
            event["seconds"] = time.perf_counter()-began
            if self.hook is not None:
                self.hook(event["status"], event)

    def receipt(self):
        return dict(limits=LIMITS, counts=dict(self.counts),
                    elapsed_seconds=time.perf_counter()-self.started,
                    seconds_limit=MAX_SECONDS, blocked=self.blocked,
                    event_status_counts={name: sum(e["status"] == name for e in self.events)
                         for name in ("started", "completed", "failed")},
                    events=len(self.events))


def exp_negative_interval(z, budget):
    """A rational interval for exp(-z), on 0<z<=196.608."""
    real_fraction(z)
    require(0 < z <= F(24576, 125), "Frozen maximum Poisson argument")
    x = z/512
    require(0 < x < F(2, 5), "Taylor argument contract")
    term, partial = F(1), F(1)
    budget.tick("exp_series_term")
    for n in range(1, 49):
        budget.tick("exp_series_term")
        term *= x/n
        partial += term
    following = term*x/49
    remainder = following/(1-x/50)
    lo = floor_scaled(1/(partial+remainder), POISSON_DEN)
    hi = ceil_scaled(1/partial, POISSON_DEN)
    for _ in range(9):
        budget.tick("exp_square")
        lo = lo*lo//POISSON_DEN
        hi = ceil_ratio(hi*hi, POISSON_DEN)
    require(0 <= lo <= hi <= POISSON_DEN, "Exponential probability enclosure")
    return lo, hi


def poisson_table(grid, duration, budget, record):
    require(grid in GRID_DATA, "Frozen grid")
    real_fraction(duration)
    require(F(1, 10) <= duration <= F(6, 5)
            and (duration/F(1, 10)).denominator == 1, "Frozen active-time arguments")
    settings = GRID_DATA[grid]
    delta, K = settings["delta"], settings["K"]
    nu = 2*D/delta**2
    z = nu*duration
    record.update(status="started", grid=grid, duration=duration, nu=nu, z=z,
                  K=K, weights_completed=0, weights=[], denominator=str(POISSON_DEN))
    with budget.scope("weight_table", grid=grid, duration=str(duration)):
        low, high = exp_negative_interval(z, budget)
        weights, rational_weights = [], []
        epsilon, mass = F(0), F(0)
        prefix_low, prefix_high = 0, 0
        for j in range(K+2):
            if j:
                budget.tick("poisson_update")
                denominator = z.denominator*j
                low = low*z.numerator//denominator
                high = ceil_ratio(high*z.numerator, denominator)
                high = min(POISSON_DEN, high)  # proved Poisson probability <= 1
            require(0 <= low <= high <= POISSON_DEN, "Poisson enclosure")
            if j == K+1:
                record["next_weight_counts"] = (str(low), str(high))
                next_upper = F(high, POISSON_DEN)
                break
            midpoint = F(low+high, 2*POISSON_DEN)
            value = float(midpoint)
            require(math.isfinite(value) and 0 <= value <= 1, "Stored Poisson weight")
            exact = dyadic(value)
            error = max(abs(exact-F(low, POISSON_DEN)),
                        abs(exact-F(high, POISSON_DEN)))
            epsilon += error
            mass += exact
            prefix_low += low
            prefix_high += high
            weights.append(value)
            rational_weights.append(exact)
            record["weights"].append(dict(j=j, low_count=str(low), high_count=str(high),
                float_hex=value.hex(), stored_exact=exact, coefficient_error=error))
            record["weights_completed"] = j+1
        require(z < K+2, "Geometric Poisson tail ratio")
        tail = next_upper/(1-z/F(K+2))
        require(F(prefix_low, POISSON_DEN) <= 1
                <= F(prefix_high, POISSON_DEN)+tail, "Poisson mass enclosed")
        require(tail <= F(1, 10**20), "Predetermined finite Poisson tail gate")
        record.update(status="completed", tail_upper=tail, coefficient_l1_error=epsilon,
            stored_weight_mass=mass, prefix_mass_interval=(
                F(prefix_low, POISSON_DEN), F(prefix_high, POISSON_DEN)),
            zero_binary64_weights=sum(x == 0. for x in weights),
            exponent_evaluations=0, gaussian_evaluations=0,
            probability_interpretation="Exact CTMC CDF enclosed pointwise; finite polynomial is not a whole-time CDF")
        return dict(grid=grid, duration=duration, nu=nu, z=z, K=K,
                    weights=tuple(weights), rational_weights=tuple(rational_weights),
                    tail=tail, epsilon=epsilon, mass=mass)


def exact_float_dot(weights, values):
    """The actual sequential binary64 dot plus its exact rational residual."""
    require(len(weights) == len(values), "Dot length")
    total = 0.
    exact = F(0)
    for a, b in zip(weights, values):
        a, b = float(a), float(b)
        require(math.isfinite(a) and math.isfinite(b) and a >= 0 and b >= 0,
                "Nonnegative finite dot inputs")
        total = total+a*b
        exact += dyadic(a)*dyadic(b)
    require(math.isfinite(total), "Finite weighted sum")
    return total, exact, abs(dyadic(total)-exact)
