"""Exact simplex-box propagation through externally fixed affine Plans.

For each basis law, flow.enclose supplies L <= P <= U for the true stochastic
transition matrix. Nonnegative p gives p L[:,j] <= (p P)[j] <= p U[:,j].
Optimizing these linear objectives over {l <= p <= u, sum(p)=1} is exact by
greedy residual-mass allocation. Mass-one tightening preserves that set.
No interval normalization, additional L1/2 factor, or float state occurs here.
This is a composition interface, not a new Markov/LP algorithm or a guarantee
for state-dependent schedules. Resource limits apply to each advance call.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import json

from .flow import Plan, _difference, _norm, _product, enclose

MAX_DIM, MAX_PLANS, MAX_CALLS, MAX_BASIS_STEPS = 16, 16, 128, 1024
MAX_PLAN_BITS, MAX_FRACTION_BITS, MAX_JSON_BYTES = 128, 4096, 131072
SCHEMA = "hepta.hcsn.simplex-box-law.v1"


def _fraction(value, limit=MAX_FRACTION_BITS):
    if (type(value) is not F or abs(value.numerator).bit_length() > limit
            or value.denominator.bit_length() > limit):
        raise ValueError("exact Fraction required within the rational bit budget")
    return value


@dataclass(frozen=True)
class Law:
    lower: tuple
    upper: tuple

    def __post_init__(self):
        if (type(self.lower) is not tuple or type(self.upper) is not tuple
                or not 2 <= len(self.lower) <= MAX_DIM or len(self.lower) != len(self.upper)):
            raise ValueError("equal immutable tuples of dimension 2 through 16 required")
        for lo, hi in zip(self.lower, self.upper):
            _fraction(lo)
            _fraction(hi)
            if not 0 <= lo <= hi <= 1:
                raise ValueError("probability endpoints must satisfy 0 <= lower <= upper <= 1")
        if sum(self.lower, F()) > 1 or sum(self.upper, F()) < 1:
            raise ValueError("empty simplex-box")

    def tighten(self):
        """Exact coordinate ranges of this simplex-box; no normalization."""
        sl, su = sum(self.lower, F()), sum(self.upper, F())
        return Law(tuple(max(lo, 1-su+hi) for lo, hi in zip(self.lower, self.upper)),
                   tuple(min(hi, 1-sl+lo) for lo, hi in zip(self.lower, self.upper)))


def extreme(law, costs, *, maximize=False):
    """Exact linear objective extremum, with deterministic cost ordering."""
    if type(law) is not Law or type(maximize) is not bool:
        raise ValueError("Law and boolean maximization flag required")
    if type(costs) is not tuple or len(costs) != len(law.lower):
        raise ValueError("one exact cost per state required")
    for cost in costs:
        _fraction(cost)
    remaining = 1-sum(law.lower, F())
    value = sum((lo*c for lo, c in zip(law.lower, costs)), F())
    for i in sorted(range(len(costs)), key=lambda j: costs[j], reverse=maximize):
        mass = min(remaining, law.upper[i]-law.lower[i])
        value += mass*costs[i]
        remaining -= mass
        if not remaining:
            break
    if remaining:
        raise ValueError("infeasible residual mass")
    return value


def _validate_plan(schedule, size):
    if type(schedule) is not Plan or type(schedule.steps) is not int or not 1 <= schedule.steps <= 128:
        raise ValueError("original Plan with 1 through 128 steps required")
    for matrix in (schedule.left, schedule.right):
        if type(matrix) is not tuple or len(matrix) != size:
            raise ValueError("Plan and Law dimensions must match")
        for i, row in enumerate(matrix):
            if type(row) is not tuple or len(row) != size:
                raise ValueError("square immutable Plan matrix required")
            for q in row:
                _fraction(q, MAX_PLAN_BITS)
            if any(q < 0 for j, q in enumerate(row) if i != j) or sum(row, F()) != 0:
                raise ValueError("exact conservative generator required")
    h = _fraction(schedule.duration, MAX_PLAN_BITS)
    if h <= 0 or _fraction(schedule.tolerance, MAX_PLAN_BITS) <= 0:
        raise ValueError("positive exact duration and tolerance required")
    delta = _difference(schedule.right, schedule.left)
    slope = _norm(delta)
    comm = _norm(_difference(_product(schedule.left, delta), _product(delta, schedule.left)))
    square, n = _norm(_product(delta, delta)), schedule.steps
    bound = F() if comm == 0 else min(F(2), slope*h/(4*n),
                comm*h*h/(12*n*n)+square*h*h/(64*n*n*n))
    recorded = (schedule.delta_norm, schedule.commutator_norm,
                schedule.delta_squared_norm, schedule.bound)
    for value in recorded:
        _fraction(value)
    if recorded != (slope, comm, square, bound):
        raise ValueError("Plan metadata differs from the exact generator calculation")


def advance(law, plans, *, bits=52, max_terms=128,
            max_basis_calls=MAX_CALLS, max_basis_steps=MAX_BASIS_STEPS):
    """Outer enclosure of a fixed sequence; an empty sequence is the identity."""
    if type(law) is not Law:
        raise ValueError("Law required")
    law.__post_init__()
    if type(plans) not in (tuple, list) or len(plans) > MAX_PLANS:
        raise ValueError("at most 16 explicitly supplied Plans required")
    plans = tuple(plans)
    for value, lo, hi in ((bits, 16, 80), (max_terms, 32, 256),
                          (max_basis_calls, 1, MAX_CALLS), (max_basis_steps, 1, MAX_BASIS_STEPS)):
        if type(value) is not int or not lo <= value <= hi:
            raise ValueError("integer resource setting outside the declared profile")
    size = len(law.lower)
    for schedule in plans:
        _validate_plan(schedule, size)
    if size*len(plans) > max_basis_calls or size*sum(p.steps for p in plans) > max_basis_steps:
        raise ValueError("sequence exceeds the total basis-call or basis-step budget")
    for schedule in plans:
        rows = []
        for i in range(size):
            enclosed = enclose(schedule, [int(i == j) for j in range(size)],
                               bits=bits, max_terms=max_terms)
            rows.append(Law(tuple(enclosed["exact_lower"]), tuple(enclosed["exact_upper"])).tighten())
        low = tuple(extreme(law, tuple(row.lower[j] for row in rows)) for j in range(size))
        high = tuple(extreme(law, tuple(row.upper[j] for row in rows), maximize=True)
                     for j in range(size))
        law = Law(low, high).tighten()
    return law


def dumps(law):
    """Lossless Law only; caller separately binds plans, position, layout and code."""
    if type(law) is not Law:
        raise ValueError("Law required")
    law.__post_init__()
    encode = lambda values: [[str(x.numerator), str(x.denominator)] for x in values]
    text = json.dumps({"schema": SCHEMA, "encoding": "exact_fraction",
                       "dimension": len(law.lower), "lower": encode(law.lower),
                       "upper": encode(law.upper)}, sort_keys=True, separators=(",", ":"))
    if len(text.encode("utf-8")) > MAX_JSON_BYTES:
        raise ValueError("checkpoint exceeds the JSON byte budget")
    return text


def _unique(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("duplicate JSON keys")
    return out


def _decode(pair):
    if type(pair) is not list or len(pair) != 2:
        raise ValueError("fraction must be a numerator/denominator pair")
    if any(type(s) is not str or not 1 <= len(s) <= 1234
           or any(c not in "0123456789" for c in s) for s in pair):
        raise ValueError("bounded nonnegative integer strings required")
    a, b = map(int, pair)
    if b == 0 or max(a.bit_length(), b.bit_length()) > MAX_FRACTION_BITS:
        raise ValueError("invalid denominator or rational bit budget")
    value = F(a, b)
    if pair != [str(value.numerator), str(value.denominator)]:
        raise ValueError("canonical reduced fractions required")
    return value


def loads(text):
    if type(text) is not str or len(text.encode("utf-8")) > MAX_JSON_BYTES:
        raise ValueError("bounded JSON text required")
    try:
        doc = json.loads(text, object_pairs_hook=_unique)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("invalid JSON checkpoint") from exc
    if (type(doc) is not dict or set(doc) != {"schema", "encoding", "dimension", "lower", "upper"}
            or doc["schema"] != SCHEMA or doc["encoding"] != "exact_fraction"
            or type(doc["dimension"]) is not int or not 2 <= doc["dimension"] <= MAX_DIM):
        raise ValueError("unsupported law schema, encoding or dimension")
    if any(type(doc[k]) is not list or len(doc[k]) != doc["dimension"] for k in ("lower", "upper")):
        raise ValueError("checkpoint endpoint dimensions differ")
    return Law(tuple(map(_decode, doc["lower"])), tuple(map(_decode, doc["upper"])))
