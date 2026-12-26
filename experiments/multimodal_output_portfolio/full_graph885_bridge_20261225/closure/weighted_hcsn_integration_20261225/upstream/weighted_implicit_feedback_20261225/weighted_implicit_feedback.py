"""A new visible-Bernoulli profile of the frozen h=1 implicit NDU driver.

This module is a finite synthetic reference, not a replacement for the old QVI
profile. The coefficient map and implicit equation match innovation_driver.py
at commit 887c7e8139cacac1f154e58485311b3a47608164. Signal probabilities and
posteriors are exogenous, declared conditional laws, never oracle target bits.
Only current-state-measurable deterministic edge fees are supported; fees are
deducted OUTSIDE the current implicit driver, as in the frozen objective.
"""

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import math
import sys

PROFILE = "hepta.ndu.visible-bernoulli.implicit-h1.bounded-continuation.reference.v1"
WEIGHT = ((.18, -.11, .09), (-.08, .14, .12), (.13, .06, -.10),
          (.07, -.12, .16), (-.16, .09, .11), (.12, .15, -.07),
          (.10, -.06, .13), (-.09, .08, .17))
BIAS, BASE, SCALE = (.10, -.15, .05), (.05, .02, .10), (.075, .0425, .15)
COEFFICIENT_LIMITS = ((.05, .125), (.02, .0625), (.10, .25))


def _real(value, name):
    if isinstance(value, bool) or not isinstance(value, (float, int, Fraction)):
        raise ValueError(name + " must be a finite real scalar")
    try:
        out = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(name + " is unrepresentable") from exc
    if not math.isfinite(out):
        raise ValueError(name + " must be finite")
    return out


def probability(value):
    """Preserve both rare tails when an exact Fraction is supplied.

    A float is interpreted as its actual binary64 value. For instance,
    1-1e-300 is already 1.0 before this call; use Fraction to retain that tail.
    Positive rational probabilities that underflow binary64 are rejected.
    """
    _real(value, "probability")
    result = Fraction(value)
    if not 0 <= result <= 1:
        raise ValueError("probability must be in [0,1]")
    if any(float(w) == 0.0 for w in (result, 1-result) if w > 0):
        raise FloatingPointError("positive probability underflows binary64")
    return result


def _sigmoid(raw):
    tail = math.exp(-abs(raw))
    return 1/(1+tail) if raw >= 0 else tail/(1+tail)


def _sigmoid_derivative(raw):
    tail = math.exp(-abs(raw))
    return tail/(1+tail)**2


@dataclass(frozen=True)
class Coefficients:
    rho: float
    cubic: float
    amplitude: float
    raw: tuple | None = None

    def __post_init__(self):
        for name, value, (lower, upper) in zip(
                ("rho", "cubic", "amplitude"),
                (self.rho, self.cubic, self.amplitude), COEFFICIENT_LIMITS):
            value = _real(value, name)
            if not lower <= value <= upper:
                raise ValueError(name + " is outside the original driver domain")
            object.__setattr__(self, name, value)
        if self.raw is not None:
            if not isinstance(self.raw, tuple) or len(self.raw) != 3:
                raise ValueError("preference raw coordinates must be a three-tuple")
            checked = tuple(_real(x, "preference raw coordinate") for x in self.raw)
            expected = tuple(BASE[j]+SCALE[j]*_sigmoid(checked[j]) for j in range(3))
            if expected != (self.rho, self.cubic, self.amplitude):
                raise ValueError("raw coordinates do not produce the coefficients")
            object.__setattr__(self, "raw", checked)


def coefficients_from_features(features):
    if not isinstance(features, (tuple, list)) or len(features) != 8:
        raise ValueError("eight finite visible features are required")
    features = tuple(_real(x, "visible feature") for x in features)
    try:
        raw = tuple(math.fsum(features[i]*WEIGHT[i][j] for i in range(8))+BIAS[j]
                    for j in range(3))
    except (OverflowError, ValueError) as exc:
        raise FloatingPointError("preference affine map is unrepresentable") from exc
    if not all(math.isfinite(x) for x in raw):
        raise FloatingPointError("preference affine map is nonfinite")
    return Coefficients(*(BASE[j]+SCALE[j]*_sigmoid(raw[j]) for j in range(3)), raw=raw)


@dataclass(frozen=True)
class ContinuationBox:
    lower: float
    upper: float

    def __post_init__(self):
        lower, upper = _real(self.lower, "lower bound"), _real(self.upper, "upper bound")
        if lower >= upper:
            raise ValueError("continuation interval must have positive width")
        object.__setattr__(self, "lower", lower)
        object.__setattr__(self, "upper", upper)

    def check(self, coefficients):
        # Exact comparison of the declared binary64 endpoints and coefficient.
        width = Fraction(self.upper)-Fraction(self.lower)
        margin = 1-2*Fraction(coefficients.amplitude)*width
        if margin <= 0:
            raise ValueError("the required uniform monotonicity condition 2*A*R < 1 fails")
        return float(margin)

    def value(self, value):
        value = _real(value, "continuation value")
        if not self.lower <= value <= self.upper:
            raise ValueError("continuation value lies outside its declared interval")
        return value


@dataclass(frozen=True)
class Step:
    value: float
    mean: float
    z: float
    denominator: float
    g_z: float
    residual: float
    weights: tuple
    child_derivatives: tuple
    coefficient_derivatives: tuple
    probability_derivative: float | None
    feature_derivatives: tuple | None
    monotonicity_margin: float
    profile: str = PROFILE


def _solve_cubic(rhs, rho, cubic):
    linear = 1+rho
    endpoint = rhs/linear
    low, high = min(0.0, endpoint), max(0.0, endpoint)
    for _ in range(128):
        mid = low+(high-low)/2
        if mid == low or mid == high:
            break
        residual = linear*mid+cubic*mid**3-rhs
        if residual >= 0:
            high = mid
        else:
            low = mid
    candidates = (low, high, low+(high-low)/2)
    value = min(candidates, key=lambda x: abs(linear*x+cubic*x**3-rhs))
    residual = linear*value+cubic*value**3-rhs
    return value, residual


def implicit_bernoulli(children, probability_plus, coefficients, bounds):
    """Solve the original driver under the true visible Bernoulli law.

    `children` is (minus, plus). An impossible branch MUST be None and is never
    evaluated. A possible branch must contain its finite conditional value.
    The probability derivative holds child values and coefficients fixed. At
    exact endpoints it is None: no continuation for the absent event exists.
    """
    if not isinstance(coefficients, Coefficients) or not isinstance(bounds, ContinuationBox):
        raise ValueError("checked original coefficients and continuation bounds required")
    if not isinstance(children, (tuple, list)) or len(children) != 2:
        raise ValueError("two ordered visible result classes required")
    p_exact = probability(probability_plus)
    weights_exact = (1-p_exact, p_exact)
    weights = tuple(float(w) for w in weights_exact)
    values = []
    for child, weight in zip(children, weights_exact):
        if weight == 0:
            if child is not None:
                raise ValueError("an impossible branch must be absent, not fabricated")
            values.append(None)
        else:
            if child is None:
                raise ValueError("a possible branch lacks its conditional value")
            values.append(bounds.value(child))
    margin = bounds.check(coefficients)
    q, p = weights
    delta = 0.0 if p_exact in (0, 1) else values[1]-values[0]
    # Multiply square roots, not probabilities: p*q itself may underflow.
    s = math.sqrt(p)*math.sqrt(q)
    z = s*delta
    mean = math.fsum(w*v for w, v in zip(weights, values) if v is not None)
    t = math.tanh(z)
    # Same stable derivative as 4*q.sigmoid_derivative(2*z) upstream.
    sech2 = 4*_sigmoid_derivative(2*z)
    tanhc = t/z if z != 0 else 1.0
    rho, cubic, amplitude = coefficients.rho, coefficients.cubic, coefficients.amplitude
    rhs = mean-amplitude*t*t
    try:
        value, residual = _solve_cubic(rhs, rho, cubic)
        denominator = 1+rho+3*cubic*value*value
        g_z = -2*amplitude*t*sech2
        correction = 2*amplitude*delta*tanhc*sech2
        # Algebraically p_i +/- g_z*sqrt(p*q), without rare-tail cancellation.
        child_derivatives = (q*(1+p*correction)/denominator,
                             p*(1-q*correction)/denominator)
        coefficient_derivatives = (-value/denominator, -value**3/denominator,
                                   -t*t/denominator)
        probability_derivative = (None if p_exact in (0, 1) else
            (delta-amplitude*(q-p)*delta*delta*tanhc*sech2)/denominator)
        feature_derivatives = None
        if coefficients.raw is not None:
            raw_grad = tuple(coefficient_derivatives[j]*SCALE[j]
                             *_sigmoid_derivative(coefficients.raw[j]) for j in range(3))
            feature_derivatives = tuple(math.fsum(raw_grad[j]*WEIGHT[i][j] for j in range(3))
                                        for i in range(8))
    except (OverflowError, ZeroDivisionError) as exc:
        raise FloatingPointError("implicit driver is not representable in binary64") from exc
    finite = [value, mean, z, denominator, g_z, residual, *child_derivatives,
              *coefficient_derivatives, *(feature_derivatives or ())]
    if probability_derivative is not None:
        finite.append(probability_derivative)
    if (not all(math.isfinite(x) for x in finite)
            or any(d <= 0 for w, d in zip(weights_exact, child_derivatives) if w > 0)
            or any(d != 0 for w, d in zip(weights_exact, child_derivatives) if w == 0)
            or abs(residual) > 32*sys.float_info.epsilon*(1+abs(rhs))):
        raise FloatingPointError("implicit-driver numerical qualification failed")
    return Step(value, mean, z, denominator, g_z, residual, weights, child_derivatives,
                coefficient_derivatives, probability_derivative, feature_derivatives, margin)


def pullback(step, value_bar):
    """Local VJP; Bayes/state-transition dependencies must also be chained.

    Endpoint probability cotangents remain unsupported (None). Coefficients
    are frozen preference parameters; feature cotangents still pass to the
    upstream physical state, as in the original driver.
    """
    if not isinstance(step, Step):
        raise ValueError("a qualified implicit step is required")
    bar = _real(value_bar, "value cotangent")
    result = {
        "children": tuple(bar*x for x in step.child_derivatives),
        "coefficients": tuple(bar*x for x in step.coefficient_derivatives),
        "probability_plus": None if step.probability_derivative is None else bar*step.probability_derivative,
        "features": None if step.feature_derivatives is None else tuple(bar*x for x in step.feature_derivatives),
    }
    values = list(result["children"])+list(result["coefficients"])+list(result["features"] or ())
    if result["probability_plus"] is not None:
        values.append(result["probability_plus"])
    if not all(math.isfinite(x) for x in values):
        raise FloatingPointError("local implicit cotangent is unrepresentable")
    return result


def subtract_current_fee(step, fee):
    if not isinstance(step, Step):
        raise ValueError("a qualified current implicit step is required")
    fee = _real(fee, "current deterministic fee")
    if fee < 0:
        raise ValueError("current deterministic fee must be nonnegative")
    result = step.value-fee
    if not math.isfinite(result):
        raise FloatingPointError("fee-adjusted value is not representable")
    return result


@dataclass(frozen=True)
class SignalLaw:
    plus_given_zero: Fraction
    plus_given_one: Fraction

    def __post_init__(self):
        for name in ("plus_given_zero", "plus_given_one"):
            object.__setattr__(self, name, probability(getattr(self, name)))


@dataclass(frozen=True)
class VisibleBranch:
    observation: int
    probability: Fraction
    posterior_one: Fraction


def visible_branches(prior_one, signal):
    """Joint target/observable law -> actual result masses and Bayes beliefs."""
    prior = probability(prior_one)
    if not isinstance(signal, SignalLaw):
        raise ValueError("a declared visible conditional signal law is required")
    result = []
    for bit in (0, 1):
        k0 = signal.plus_given_zero if bit else 1-signal.plus_given_zero
        k1 = signal.plus_given_one if bit else 1-signal.plus_given_one
        target_zero, target_one = (1-prior)*k0, prior*k1
        mass = target_zero+target_one
        if mass:
            probability(mass)
            result.append(VisibleBranch(bit, mass, target_one/mass))
    return tuple(result)


def terminal_unknown_target(prior_one, output):
    """CE of 0/1 correctness under the actual remaining target law.

    The output is fixed before unknown Y is scored. Only STOP integrates this
    terminal risk; no hidden target is supplied as a visible feedback branch.
    """
    prior = probability(prior_one)
    if type(output) is not int or output not in (0, 1):
        raise ValueError("terminal output must be bit 0 or 1")
    eta = 4.0
    correct = prior if output else 1-prior
    if correct == 0:
        return 0.0
    if correct == 1:
        return 1.0
    # Choose the small tail and avoid 1 minus a rounded near-one probability.
    if correct <= Fraction(1, 2):
        return -math.log1p(float(correct)*math.expm1(-eta))/eta
    return 1-math.log1p(float(1-correct)*math.expm1(eta))/eta


@dataclass(frozen=True)
class FeedbackConfig:
    prior_one: Fraction
    signal: SignalLaw
    budget: int = 3
    query_fee: float = .02
    stop_fee: float = .01
    evolve_visible_features: bool = True

    def __post_init__(self):
        object.__setattr__(self, "prior_one", probability(self.prior_one))
        if not isinstance(self.signal, SignalLaw) or type(self.budget) is not int or not 1 <= self.budget <= 3:
            raise ValueError("a declared signal and budget 1..3 are required")
        for name in ("query_fee", "stop_fee"):
            value = _real(getattr(self, name), name)
            if not 0 <= value <= .1:
                raise ValueError("reference fees must lie in [0,.1]")
            object.__setattr__(self, name, value)
        if type(self.evolve_visible_features) is not bool:
            raise ValueError("preference evolution mode must be boolean")


REFERENCE_BOX = ContinuationBox(-.35, 1.0)


def visible_features(prior, history, remaining, evolve=True):
    """Synthetic visible state proxy, not the full physical all8 QVI state."""
    if not evolve:
        return (0.0,)*8
    last = 0.0 if not history else float(2*history[-1]-1)
    return (float(2*prior-1), last, len(history)/2, remaining/3, 0.0, 0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Decision:
    value: float
    plan: tuple


def solve_feedback(config):
    """Exact finite policy set, binary64 arithmetic; reserve one STOP unit."""
    if not isinstance(config, FeedbackConfig):
        raise ValueError("a frozen finite feedback configuration is required")

    @lru_cache(None)
    def solve(prior, history, remaining):
        choices = [Decision(terminal_unknown_target(prior, bit)-config.stop_fee, ("stop", bit))
                   for bit in (0, 1)]
        if remaining > 1:
            branches = visible_branches(prior, config.signal)
            values, plans, pplus = [None, None], [None, None], Fraction(0)
            for branch in branches:
                child = solve(branch.posterior_one, history+(branch.observation,), remaining-1)
                values[branch.observation], plans[branch.observation] = child.value, child.plan
                if branch.observation:
                    pplus = branch.probability
            features = visible_features(prior, history, remaining, config.evolve_visible_features)
            step = implicit_bernoulli(values, pplus, coefficients_from_features(features), REFERENCE_BOX)
            choices.append(Decision(subtract_current_fee(step, config.query_fee), ("query", *plans)))
        return max(choices, key=lambda item: item.value)

    return solve(config.prior_one, (), config.budget)


@lru_cache(None)
def all_plans(budget):
    if type(budget) is not int or not 1 <= budget <= 3:
        raise ValueError("policy enumeration is restricted to budgets 1..3")
    stops = (("stop", 0), ("stop", 1))
    if budget == 1:
        return stops
    return stops+tuple(("query", left, right)
                       for left in all_plans(budget-1) for right in all_plans(budget-1))
