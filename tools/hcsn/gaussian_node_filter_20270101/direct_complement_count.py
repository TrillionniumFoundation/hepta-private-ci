"""Direct-complement F64 candidate for the unchanged bounded continuous prior."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math

MAX_HORIZON = 64
MAX_SHAPE = 8
MAX_FRACTION_BITS = 1024
SCHEMA = "hepta.continuous-count-bayes.direct-complements.v1"


def exact_int(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(name + " outside its exact integer domain")
    return value


def integral_table(alpha, beta, side, horizon):
    """Unnormalised truncated Beta moments, then exact predictive ratios."""
    moments = []
    for n in range(horizon + 2):
        degree = alpha + beta + n - 1
        row = [1]
        for j in range(degree):
            row.append(row[-1] * (degree - j) // (j + 1))
        prefixes = []
        total = 0
        for value in row:
            total += value
            prefixes.append(total)
        if total != 1 << degree:
            raise ArithmeticError("binomial identity failed")
        values = []
        for successes in range(n + 1):
            u = alpha + successes
            numerator = prefixes[u - 1]
            if side == "lower":
                numerator = total - numerator
            denominator = (1 << degree) * degree * math.comb(degree - 1, u - 1)
            value = Fraction(numerator, denominator)
            if min(value.numerator, value.denominator) <= 0:
                raise ArithmeticError("positive truncated moment required")
            if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_FRACTION_BITS:
                raise ValueError("exact table exceeds the declared bit budget")
            values.append(value)
        moments.append(tuple(values))
    ratios = []
    for n in range(horizon + 1):
        row = tuple(moments[n + 1][s + 1] / moments[n][s] for s in range(n + 1))
        for value in row:
            if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_FRACTION_BITS:
                raise ValueError("predictive ratio exceeds the declared bit budget")
            if side == "upper" and not Fraction(1, 2) < value < 1:
                raise ArithmeticError("emission probability outside truncated support")
            if side == "lower" and not 0 < value < Fraction(1, 2):
                raise ArithmeticError("hazard probability outside truncated support")
        ratios.append(row)
    return tuple(ratios)


@dataclass(frozen=True)
class State:
    model_id: str
    cursor: int
    masses: tuple


@dataclass(frozen=True)
class Step:
    state: State
    forecast_plus: float
    evidence: float
    evaluated_branches: int
    pre_normalization_mass: float


class ContinuousCountBayes:
    """Fixed p,h drawn once per flow; h is not a parameter-reset rate."""

    def __init__(self, horizon=64, p_alpha=1, p_beta=1, h_alpha=1, h_beta=1):
        self.horizon = exact_int(horizon, 1, MAX_HORIZON, "horizon")
        shapes = (p_alpha, p_beta, h_alpha, h_beta)
        for value in shapes:
            exact_int(value, 1, MAX_SHAPE, "Beta shape")
        self.config = dict(schema=SCHEMA, horizon=horizon,
                          p_alpha=p_alpha, p_beta=p_beta,
                          h_alpha=h_alpha, h_beta=h_beta,
                          initial_plus_numerator=1, initial_plus_denominator=2,
                          first_observation_has_hazard=False)
        raw = json.dumps(self.config, sort_keys=True, separators=(",", ":")).encode()
        self.identity = hashlib.sha256(raw).hexdigest()
        self._p_exact = integral_table(p_alpha, p_beta, "upper", horizon)
        self._h_exact = integral_table(h_alpha, h_beta, "lower", horizon)
        self._p = tuple(tuple(float(x) for x in r) for r in self._p_exact)
        self._h = tuple(tuple(float(x) for x in r) for r in self._h_exact)
        self._p_not = tuple(tuple(float(1 - x) for x in r) for r in self._p_exact)
        self._h_not = tuple(tuple(float(1 - x) for x in r) for r in self._h_exact)

    def initial(self):
        return State(self.identity, 0, (0.5, 0.5))

    def validate(self, state):
        if type(state) is not State or state.model_id != self.identity:
            raise ValueError("reference model identity differs")
        t = exact_int(state.cursor, 0, self.horizon, "cursor")
        expected = 2 if t == 0 else 2 * t * (t + 1)
        if type(state.masses) is not tuple or len(state.masses) != expected:
            raise ValueError("complete bounded (sign, flips, correct) state required")
        if any(type(x) is not float or not math.isfinite(x) or x < 0 for x in state.masses):
            raise ValueError("finite nonnegative F64 masses required")
        if abs(math.fsum(state.masses) - 1.0) > 1e-12:
            raise ValueError("normalised state required")

    @staticmethod
    def _entries(state):
        t = state.cursor
        if t == 0:
            for sign in range(2):
                yield sign, 0, 0, state.masses[sign]
            return
        for sign in range(2):
            for flips in range(t):
                for correct in range(t + 1):
                    index = (sign * t + flips) * (t + 1) + correct
                    yield sign, flips, correct, state.masses[index]

    def step(self, observation, state=None):
        """Return the pre-observation forecast and post-observation joint state."""
        state = self.initial() if state is None else state
        self.validate(state)
        exact_int(observation, -1, 1, "observation")
        if observation == 0:
            raise ValueError("observation must be minus or plus")
        t = state.cursor
        if t >= self.horizon:
            raise ValueError("declared observation horizon exhausted")
        next_t = t + 1
        output = [0.0] * (2 * next_t * (next_t + 1))
        forecast_terms = []
        branches = 0
        for sign, flips, correct, mass in self._entries(state):
            if mass == 0.0:
                continue
            emission = self._p[t][correct]
            miss = self._p_not[t][correct]
            hazard = self._h[t - 1][flips] if t else 0.0
            stay = self._h_not[t - 1][flips] if t else 1.0
            for flip in ((0, 1) if t else (0,)):
                branches += 1
                next_sign, next_flips = sign ^ flip, flips + flip
                weight = mass * ((hazard if flip else stay) if t else 1.0)
                forecast_terms.append(weight * (emission if next_sign else miss))
                matched = observation == (1 if next_sign else -1)
                likelihood = emission if matched else miss
                index = (next_sign * next_t + next_flips) * (next_t + 1) + correct + int(matched)
                output[index] += weight * likelihood
        forecast = math.fsum(forecast_terms)
        evidence = math.fsum(output)
        if not 0 < forecast < 1 or not 0 < evidence <= 1:
            raise ArithmeticError("nonfinite or degenerate predictive mass")
        expected = forecast if observation == 1 else 1.0 - forecast
        if abs(evidence - expected) > 2e-12:
            raise ArithmeticError("forecast/evidence identity failed")
        result = State(self.identity, next_t, tuple(x / evidence for x in output))
        self.validate(result)
        return Step(result, forecast, evidence, branches, evidence)

    def summary(self, state):
        self.validate(state)
        positive, ps, hs, pzs, hzs, phs = [], [], [], [], [], []
        t = state.cursor
        for sign, flips, correct, mass in self._entries(state):
            z = 1 if sign else -1
            p = self._p[t][correct]
            h = self._h[max(0, t - 1)][flips]
            positive.append(mass * sign)
            ps.append(mass * p)
            hs.append(mass * h)
            pzs.append(mass * p * z)
            hzs.append(mass * h * z)
            phs.append(mass * p * h)
        plus, mean_p, mean_h = math.fsum(positive), math.fsum(ps), math.fsum(hs)
        mean_z = 2.0 * plus - 1.0
        return dict(cursor=t, posterior_plus=plus, posterior_p_mean=mean_p,
                    posterior_h_mean=mean_h,
                    covariance_p_sign=math.fsum(pzs) - mean_p * mean_z,
                    covariance_h_sign=math.fsum(hzs) - mean_h * mean_z,
                    covariance_p_h=math.fsum(phs) - mean_p * mean_h,
                    state_entries=len(state.masses),
                    owner_origin_authenticated=False,
                    physical_deadline_authenticated=False)
