"""Bounded exact history reference, without a Cell owner or native execution.

Initially fair hidden sign; episode-fixed independent p ~ U(1/2,1) and
h ~ U(0,1/2). The first observation has no preceding switch.
"""
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import comb

MAX_HORIZON = 128


@lru_cache(maxsize=65536)
def integral(successes, failures, upper):
    """Exact uniform-half integral, using positive binomial sums."""
    if (type(successes) is not int or type(failures) is not int
            or successes < 0 or failures < 0
            or successes + failures > MAX_HORIZON + 1 or type(upper) is not bool):
        raise ValueError("bounded nonnegative integer exponents required")
    degree = successes + failures
    indices = range(successes + 1) if upper else range(successes + 1, degree + 2)
    return Fraction(sum(comb(degree + 1, j) for j in indices),
                    (1 << degree) * (degree + 1) * comb(degree, successes))


@dataclass(frozen=True)
class CountHistory:
    """Immutable coefficients; structure validation does not authenticate history."""
    history: tuple
    horizon: int
    rows: tuple  # (terminal sign, switches, correct emissions, path count)

    @property
    def cursor(self):
        return len(self.history)

    def validate_structure(self):
        t = self.cursor
        if (type(self.horizon) is not int or not 1 <= self.horizon <= MAX_HORIZON
                or type(self.history) is not tuple or t > self.horizon
                or any(type(y) is not int or y not in (-1, 1) for y in self.history)
                or type(self.rows) is not tuple or not self.rows):
            raise ValueError("bounded history structure required")
        previous, total = None, 0
        for row in self.rows:
            if (type(row) is not tuple or len(row) != 4
                    or any(type(value) is not int for value in row)):
                raise ValueError("exact integer row required")
            z, switches, correct, coefficient = row
            key = z, switches, correct
            if (z not in (-1, 1) or not 0 <= switches <= max(0, t - 1)
                    or not 0 <= correct <= t or coefficient <= 0
                    or coefficient > (1 << max(0, t - 1))
                    or (previous is not None and key <= previous)):
                raise ValueError("path count bounds or row order")
            previous, total = key, total + coefficient
        if total != (2 if t == 0 else 1 << t):
            raise ValueError("path count conservation")
        if t == 0 and self.rows != ((-1, 0, 0, 1), (1, 0, 0, 1)):
            raise ValueError("exact initial state required")


def seed(horizon=MAX_HORIZON):
    state = CountHistory((), horizon, ((-1, 0, 0, 1), (1, 0, 0, 1)))
    state.validate_structure()
    return state


def advance(state, observation):
    state.validate_structure()
    if type(observation) is not int or observation not in (-1, 1):
        raise ValueError("one exact binary observation required")
    if state.cursor == state.horizon:
        raise ValueError("explicit history horizon exhausted")
    counts = {}
    for z, switches, correct, coefficient in state.rows:
        for following in ((z,) if state.cursor == 0 else (-1, 1)):
            key = following, switches + int(following != z), correct + int(following == observation)
            counts[key] = counts.get(key, 0) + coefficient
    result = CountHistory(state.history + (observation,), state.horizon,
                          tuple((*key, value) for key, value in sorted(counts.items())))
    result.validate_structure()
    return result


def replay(history, horizon=MAX_HORIZON):
    if type(history) is not tuple or len(history) > horizon:
        raise ValueError("complete bounded immutable history required")
    state = seed(horizon)
    for observation in history:
        state = advance(state, observation)
    return state


def summary(state):
    """Full-law exact moments, including a read-only next-observation query."""
    state.validate_structure()
    t, ht = state.cursor, max(0, state.cursor - 1)
    accum = {key: Fraction() for key in ("evidence", "sign", "p", "h", "p_sign", "h_sign", "ph_sign")}
    for z, switches, correct, coefficient in state.rows:
        pm, hm = integral(correct, t - correct, True), integral(switches, ht - switches, False)
        px, hx = integral(correct + 1, t - correct, True), integral(switches + 1, ht - switches, False)
        factor = Fraction(coefficient, 2)
        mass, p_mass, h_mass = factor * pm * hm, factor * px * hm, factor * pm * hx
        accum["evidence"] += mass
        accum["sign"] += z * mass
        accum["p"] += p_mass
        accum["h"] += h_mass
        accum["p_sign"] += z * p_mass
        accum["h_sign"] += z * h_mass
        accum["ph_sign"] += z * factor * px * hx
    evidence = accum["evidence"]
    if evidence <= 0:
        raise ArithmeticError("positive continuous-prior evidence required")
    result = {key: value / evidence for key, value in accum.items() if key != "evidence"}
    result["evidence"] = evidence
    result["posterior_plus"] = (1 + result["sign"]) / 2
    result["forecast_plus"] = Fraction(1, 2) + result["p_sign"] - result["sign"] / 2
    if t:
        result["forecast_plus"] += result["h_sign"] - 2 * result["ph_sign"]
    return result


def serialized_state(state):
    """Decimal count strings prevent lossy downstream binary64 JSON parsing."""
    state.validate_structure()
    return {"schema": "hepta.exact-count-history.reference.v1", "horizon": state.horizon,
            "cursor": state.cursor, "history": list(state.history),
            "rows": [[z, r, c, str(n)] for z, r, c, n in state.rows],
            "owner_admission": False, "native_execution": False}
