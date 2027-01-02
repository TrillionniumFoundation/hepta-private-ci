"""Unscaled moment NDU with joint successor and event-cost laws.

The finite transition is a declared Euler event kernel, not an exact multi-jump
simulator. Binary64 results are diagnostics, not outward intervals. Continuous
and discrete monotonicity have separate admission gates. This module does not
create a learned law, natural-media decoder, or execution permission.
"""

from dataclasses import dataclass
from fractions import Fraction
import math
from numbers import Real


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real scalar")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def logcosh(value):
    x = abs(value)
    if x < 1:
        return math.log1p(2 * math.sinh(x / 2) ** 2)
    return x + math.log1p(math.exp(-2 * x)) - math.log(2)


@dataclass(frozen=True)
class Profile:
    bound: float
    rho: float
    curvature: float
    beta: float

    def __post_init__(self):
        for name in ("bound", "rho", "curvature", "beta"):
            object.__setattr__(self, name, finite(getattr(self, name), name))
        if not (0 < self.bound <= 1e6 and self.rho > self.curvature >= 0
                and self.beta >= 0 and Fraction(self.beta) * Fraction(self.bound) <= 1):
            raise ValueError("M>0, rho>curvature>=0, beta>=0, beta*M<=1 required")
        if not math.isfinite((self.rho + self.curvature) * self.bound):
            raise ValueError("profile drift exceeds binary64 range")

    def drift(self, value):
        return self.rho * value + self.curvature * logcosh(value)

    @property
    def boundary_capacity(self):
        return self.rho * self.bound - self.curvature * logcosh(self.bound)


@dataclass(frozen=True)
class Event:
    destination: int
    rate: float
    fee: float

    def __post_init__(self):
        if type(self.destination) is not int or self.destination < 0:
            raise ValueError("event destination must be a nonnegative integer")
        for name in ("rate", "fee"):
            object.__setattr__(self, name, finite(getattr(self, name), name))
            if getattr(self, name) < 0:
                raise ValueError(f"{name} must be nonnegative")


@dataclass(frozen=True)
class Action:
    name: str
    running_cost: float
    events: tuple

    def __post_init__(self):
        if not isinstance(self.name, str) or not 1 <= len(self.name) <= 64:
            raise ValueError("bounded action name required")
        object.__setattr__(self, "running_cost", finite(self.running_cost, "running_cost"))
        object.__setattr__(self, "events", tuple(self.events))
        if self.running_cost < 0 or any(not isinstance(e, Event) for e in self.events):
            raise ValueError("nonnegative running cost and Event records required")


@dataclass(frozen=True)
class Model:
    profile: Profile
    rows: tuple

    def __post_init__(self):
        if not isinstance(self.profile, Profile):
            raise ValueError("explicit Profile required")
        rows = tuple(tuple(row) for row in self.rows)
        object.__setattr__(self, "rows", rows)
        if not 1 <= len(rows) <= 256:
            raise ValueError("one to 256 observable states required")
        for row in rows:
            if not 1 <= len(row) <= 64 or any(not isinstance(a, Action) for a in row):
                raise ValueError("one to 64 legal actions per state required")
            if len({a.name for a in row}) != len(row):
                raise ValueError("action names must be unique within a state")
            for action in row:
                if len(action.events) > 256 or any(e.destination >= len(rows) for e in action.events):
                    raise ValueError("bounded events with valid destinations required")
                k1 = sum(Fraction(e.rate) * Fraction(e.fee) for e in action.events)
                k2 = sum(Fraction(e.rate) * Fraction(e.fee) ** 2 for e in action.events)
                required = Fraction(action.running_cost) + k1 + Fraction(self.profile.beta) * k2 / 2
                # logcosh(M)<=M: compare a conservative exact rational lower
                # bound, never treat a libm evaluation as an outward proof.
                capacity = (Fraction(self.profile.rho) - Fraction(self.profile.curvature)) * Fraction(self.profile.bound)
                if required > capacity:
                    raise ValueError("event-cost second moment exceeds invariant-box capacity")

    def values(self, values):
        result = tuple(finite(v, "value") for v in values)
        if len(result) != len(self.rows) or any(v < -self.profile.bound or v > 0 for v in result):
            raise ValueError("one value in [-M,0] per state required")
        return result

    def admit_step(self, step):
        h = finite(step, "step")
        if h <= 0:
            raise ValueError("positive step required")
        max_fee = max((e.fee for row in self.rows for a in row for e in a.events if e.rate > 0), default=0)
        if Fraction(self.profile.beta) * (Fraction(self.profile.bound) + Fraction(max_fee)) > 1:
            raise ValueError("finite joint-law monotonicity requires beta*(M+max_fee)<=1")
        if not math.isfinite(h * (self.profile.rho + self.profile.curvature)):
            raise ValueError("implicit-step coefficients exceed binary64 range")
        for row in self.rows:
            for action in row:
                rate = sum(Fraction(e.rate) for e in action.events)
                if Fraction(h) * rate > 1:
                    raise ValueError("Euler event probability exceeds one")
                if any(e.rate > 0 and h * e.rate == 0 for e in action.events):
                    raise ValueError("positive event probability underflows binary64")
        return h


def joint_law(state, action, values, step):
    """Preserve parallel marks, including same-state paid events, as atoms."""
    probabilities = [step * e.rate for e in action.events if e.rate > 0]
    successors = [values[e.destination] - e.fee for e in action.events if e.rate > 0]
    probabilities.insert(0, 1 - math.fsum(probabilities))
    successors.insert(0, values[state])
    if probabilities[0] < 0:
        raise ValueError("negative no-event mass")
    return tuple(probabilities), tuple(successors)


def moments(probabilities, outcomes):
    mean = math.fsum(p * y for p, y in zip(probabilities, outcomes))
    variance = math.fsum(p * (y - mean) ** 2 for p, y in zip(probabilities, outcomes))
    if not math.isfinite(mean) or not math.isfinite(variance):
        raise ArithmeticError("joint moments exceed binary64 range")
    return mean, variance


def inverse_step(rhs, h, profile):
    lo, hi = -profile.bound, 0.0
    if rhs < lo + h * profile.drift(lo) or rhs > 0:
        raise ArithmeticError("implicit right-hand side outside admitted value image")
    if profile.curvature == 0:
        result = rhs / (1 + h * profile.rho)
        if not math.isfinite(result):
            raise ArithmeticError("nonfinite implicit value")
        return result
    for _ in range(128):
        mid = lo + (hi - lo) / 2
        if mid == lo or mid == hi:
            break
        if mid + h * profile.drift(mid) < rhs:
            lo = mid
        else:
            hi = mid
    return min((lo, hi), key=lambda u: abs(u + h * profile.drift(u) - rhs))


def action_value(state, action, values, h, profile):
    probabilities, successors = joint_law(state, action, values, h)
    mean, variance = moments(probabilities, successors)
    penalty = profile.beta * variance / (math.sqrt(1 + variance) + 1)
    return inverse_step(mean - penalty - h * action.running_cost, h, profile)


def solve(model, terminal, duration, steps, *, maximum_backups=2000000):
    """Backward DP in a fully observable finite model with a fixed objective."""
    if type(steps) is not int or not 1 <= steps <= 100000:
        raise ValueError("steps must be an integer in [1,100000]")
    if type(maximum_backups) is not int or not 1 <= maximum_backups <= 2000000:
        raise ValueError("bounded positive maximum_backups required")
    if steps * sum(len(row) for row in model.rows) > maximum_backups:
        raise ValueError("declared action-backup work limit exceeded")
    duration = finite(duration, "duration")
    h = model.admit_step(duration / steps)
    values = model.values(terminal)
    policies = []
    for _ in range(steps):
        rows = [tuple(action_value(i, a, values, h, model.profile) for a in row)
                for i, row in enumerate(model.rows)]
        chosen = tuple(max(range(len(row)), key=row.__getitem__) for row in rows)
        values = model.values(tuple(row[a] for row, a in zip(rows, chosen)))
        policies.append(chosen)
    return {"value": values, "policy_by_steps_remaining": tuple(policies), "step": h}


def continuous_rhs(model, values, policy=None):
    """Time-to-go ODE on the admitted box; caller controls integration error."""
    values = model.values(values)
    if policy is not None and (len(policy) != len(model.rows)
            or any(type(a) is not int or not 0 <= a < len(row) for a, row in zip(policy, model.rows))):
        raise ValueError("one legal fixed action per state required")
    result = []
    for i, row in enumerate(model.rows):
        scores = []
        for action in row:
            net = [(e, values[e.destination] - values[i] - e.fee)
                   for e in action.events if e.rate > 0]
            scores.append(math.fsum(e.rate * (d - 0.5 * model.profile.beta * d * d)
                                    for e, d in net) - action.running_cost)
        if not all(math.isfinite(score) for score in scores):
            raise ArithmeticError("continuous action score exceeds binary64 range")
        best = max(scores) if policy is None else scores[policy[i]]
        result.append(best - model.profile.drift(values[i]))
    if not all(math.isfinite(value) for value in result):
        raise ArithmeticError("continuous derivative exceeds binary64 range")
    return tuple(result)


def fixed_policy_sensitivity_rhs(model, values, sensitivity, policy, directions):
    """Parameter direction: (running_cost', ((rate', fee'), ...)) per state."""
    if policy is None:
        raise ValueError("explicit fixed policy required")
    values = model.values(values)
    continuous_rhs(model, values, policy)
    if len(sensitivity) != len(model.rows) or len(directions) != len(model.rows):
        raise ValueError("sensitivity/direction state count mismatch")
    sensitivity = tuple(finite(s, "sensitivity") for s in sensitivity)
    result = []
    beta = model.profile.beta
    for i, selected in enumerate(policy):
        action = model.rows[i][selected]
        dc, marks = directions[i]
        dc = finite(dc, "running cost derivative")
        if len(marks) != len(action.events):
            raise ValueError("every original event requires a matching derivative")
        terms = []
        for event, (dq, dk) in zip(action.events, marks):
            dq, dk = finite(dq, "rate derivative"), finite(dk, "fee derivative")
            d = values[event.destination] - values[i] - event.fee
            if dq != 0:
                terms.append(dq * (d - 0.5 * beta * d * d))
            delta = sensitivity[event.destination] - sensitivity[i] - dk
            if event.rate > 0 and delta != 0:
                terms.append(event.rate * (1 - beta * d) * delta)
        decay = model.profile.rho + model.profile.curvature * math.tanh(values[i])
        result.append(math.fsum(terms) - dc - decay * sensitivity[i])
    if not all(math.isfinite(value) for value in result):
        raise ArithmeticError("sensitivity derivative exceeds binary64 range")
    return tuple(result)
