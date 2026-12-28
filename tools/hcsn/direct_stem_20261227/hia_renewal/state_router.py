"""Exact advisory admission and host Q24 routing for four actual HCSN Cells.

This module has no live state owner, native softmax, scheduler, or training path.
All coordinates are normalized fractions; integer states use Q24 words.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache

from .native_renewal import Q, exact_integer_step, prepare, quantize

N, DIM = 4, 8
R, LOCAL_ALPHA, ALPHA = F(1, 2), F(3, 4), F(27, 32)
EPSILON = F(5, 4*Q)
BUDGET = ((1-ALPHA)**2*F(1, 16)-(1-ALPHA)*EPSILON)/(4+2*ALPHA+2*(1-ALPHA))
SUPPORTS = ((1, 2), (2, 3), (3, 0), (0, 1))
ORDERS = (8, 16, 24, 32, 48, 64, 96, 128)
CONTROLS = (F(-3, 16), F(-1, 16), F(1, 16), F(3, 16))


class RouterError(ValueError):
    pass


@dataclass(frozen=True)
class Row:
    support: tuple
    features: tuple
    biases: tuple
    temperature: F


@dataclass(frozen=True)
class Version:
    coefficients: tuple
    rows: tuple


@dataclass(frozen=True)
class GainBound:
    row_lipschitz: tuple
    actual_local_gains: tuple
    common_gain: F


@dataclass(frozen=True)
class Decision:
    accepted: bool
    reason: str
    drift: object
    budget: F


@dataclass(frozen=True)
class Probability:
    word: int
    lower: F
    upper: F
    order: int


@dataclass(frozen=True)
class Evaluation:
    words: tuple
    probabilities: tuple
    ideal_intervals: tuple
    error_upper: F
    local_integer_evaluations: int


def _require(condition, reason):
    if not condition:
        raise RouterError(reason)


def _tuple(value, size, reason):
    _require(type(value) is tuple and len(value) == size, reason)


def _fraction(value):
    _require(type(value) is F and value.numerator.bit_length() <= 64
             and value.denominator.bit_length() <= 64, "bounded_exact_fraction")


def _row(row):
    _require(type(row) is Row, "row_type")
    _tuple(row.support, 2, "two_fixed_ports")
    _require(all(type(j) is int and 0 <= j < N for j in row.support)
             and row.support[0] != row.support[1], "distinct_in_range_ports")
    _tuple(row.features, 2, "two_logit_feature_rows")
    _tuple(row.biases, 2, "two_logit_biases")
    for vector in row.features:
        _tuple(vector, DIM, "eight_feature_coordinates")
        for value in vector:
            _fraction(value)
    for value in (*row.biases, row.temperature):
        _fraction(value)
    _require(row.temperature > 0, "positive_temperature")
    difference = tuple((a-b)/row.temperature for a, b in zip(*row.features))
    bias = (row.biases[0]-row.biases[1])/row.temperature
    _require(abs(bias)+R*sum(map(abs, difference)) <= 8, "normalized_gap_bound")
    return bias, difference


def _coefficients(words):
    _tuple(words, 5, "five_local_words")
    _require(all(type(x) is int and 0 <= x <= Q for x in words), "local_word_domain")
    db, g, rb, da, ra = words
    _require(db+g+rb <= Q and da+ra <= Q, "local_physical_domain")
    _require(db+g <= 3*Q//4 and da <= 3*Q//4, "common_local_gain")
    return F(max(db+g, da), Q)


def gain_bound(version):
    _require(type(version) is Version, "version_type")
    _tuple(version.coefficients, N, "four_local_maps")
    _tuple(version.rows, N, "four_router_rows")
    local = tuple(_coefficients(words) for words in version.coefficients)
    row_gain = []
    for i, row in enumerate(version.rows):
        _, difference = _row(row)
        _require(row.support == SUPPORTS[i], "support_changed")
        row_gain.append(sum(map(abs, difference))/2)
    common = max(LOCAL_ALPHA*(1+R*gain) for gain in row_gain)
    _require(common <= ALPHA, "registered_common_circuit_gain")
    return GainBound(tuple(row_gain), local, common)


def prepared_version():
    rows = []
    for i in range(N):
        vector = tuple(F(1, 4) if k == 2*i+1 else F(0) for k in range(DIM))
        rows.append(Row(SUPPORTS[i], (vector, tuple(-x for x in vector)),
                        (F(0), F(0)), F(1)))
    coefficients = tuple(quantize(prepare(float(drive), 0.)) for drive in CONTROLS)
    result = Version(coefficients, tuple(rows))
    gain_bound(result)
    return result


def _local_drift(old, new):
    db, g, rb, da, ra = (F(b-a, Q) for a, b in zip(old, new))
    return max(abs(rb+(db+g)/2)+(abs(db)+abs(g))/2,
               abs(ra+da/2)+abs(da)/2)


def functional_drift(active, candidate):
    gain_bound(active)
    gain_bound(candidate)
    bounds = []
    for old_map, new_map, old_row, new_row in zip(
            active.coefficients, candidate.coefficients, active.rows, candidate.rows):
        old_bias, old_features = _row(old_row)
        new_bias, new_features = _row(new_row)
        pair_range = abs(new_bias-old_bias)+R*sum(
            abs(b-a) for a, b in zip(old_features, new_features))
        probability_l1 = min(F(2), pair_range/2)
        bounds.append(_local_drift(old_map, new_map)+LOCAL_ALPHA*R*probability_l1)
    return max(bounds)


def admit(active, candidate):
    gain_bound(active)
    try:
        drift = functional_drift(active, candidate)
    except RouterError as error:
        return Decision(False, str(error), None, BUDGET)
    return Decision(drift <= BUDGET,
                    "admitted" if drift <= BUDGET else "aggregate_functional_drift",
                    drift, BUDGET)


def stage(active, pending, candidate):
    """Pure advisory endpoint update; the caller owns completed-transition clocks."""
    _require(admit(active, pending).accepted, "existing_pending_not_admissible")
    decision = admit(active, candidate)
    return (candidate if decision.accepted else pending), decision


def _state(state):
    _tuple(state, N, "four_cell_states")
    for pair in state:
        _tuple(pair, 2, "two_state_words")
        _require(all(type(x) is int and 0 <= x <= Q for x in pair), "state_word_domain")
    return tuple(F(word, Q)-R for pair in state for word in pair)


@lru_cache(maxsize=256)
def exp_bounds(argument, order):
    """Positive Taylor terms and a geometric upper bound on the remaining tail."""
    _require(type(argument) is F and argument.numerator.bit_length() <= 4096
             and argument.denominator.bit_length() <= 4096 and 0 <= argument <= 8,
             "exponential_argument")
    _require(type(order) is int and order in ORDERS, "finite_exponential_order")
    term = total = F(1)
    for k in range(1, order+1):
        term *= argument/k
        total += term
    next_term = term*argument/(order+1)
    ratio = argument/(order+2)
    _require(ratio < 1, "positive_tail_ratio")
    return total, total+next_term/(1-ratio)


def probability_interval(row, state, order):
    bias, features = _row(row)
    centered = _state(state)
    first_minus_second = bias+sum(a*y for a, y in zip(features, centered))
    low, high = exp_bounds(abs(first_minus_second), order)
    if first_minus_second >= 0:
        exp_low, exp_high = 1/high, 1/low
    else:
        exp_low, exp_high = low, high
    return F(1)/(1+exp_high), F(1)/(1+exp_low)


def half_up(probability):
    _require(type(probability) is F and 0 <= probability <= 1, "exact_probability")
    value = probability*Q+F(1, 2)
    return value.numerator//value.denominator


def probability_word(row, state, *, orders=ORDERS):
    _require(type(orders) is tuple and 0 < len(orders) <= len(ORDERS)
             and all(type(m) is int and m in ORDERS for m in orders)
             and tuple(sorted(set(orders))) == orders, "finite_increasing_orders")
    for order in orders:
        low, high = probability_interval(row, state, order)
        lo_word, hi_word = half_up(low), half_up(high)
        if lo_word == hi_word:
            _require(0 <= lo_word <= Q, "probability_word_domain")
            return Probability(lo_word, low, high, order)
    raise RouterError("probability_rounding_unresolved")


def _mix(state, support, first):
    return tuple((first*state[support[0]][k]+(Q-first)*state[support[1]][k]+Q//2)//Q
                 for k in range(2))


def _ideal_intervals(state, support, probability, coefficients):
    mixed = []
    for k in range(2):
        a, b = (F(state[j][k], Q) for j in support)
        values = tuple(p*a+(1-p)*b for p in (probability.lower, probability.upper))
        mixed.append((min(values), max(values)))
    db, g, rb, da, ra = (F(word, Q) for word in coefficients)
    return ((db*mixed[0][0]+g*mixed[1][0]+rb,
             db*mixed[0][1]+g*mixed[1][1]+rb),
            (da*mixed[1][0]+ra, da*mixed[1][1]+ra))


def evaluate(version, state, *, orders=ORDERS):
    """Host reference only: certified softmax, Q24 mixer, integer local maps."""
    gain_bound(version)
    _state(state)
    results, probabilities, intervals = [], [], []
    error = F(0)
    for row, coefficients in zip(version.rows, version.coefficients):
        probability = probability_word(row, state, orders=orders)
        mixed = _mix(state, row.support, probability.word)
        words = exact_integer_step(mixed, coefficients)
        ideal = _ideal_intervals(state, row.support, probability, coefficients)
        error = max(error, *(max(abs(F(word, Q)-lo), abs(F(word, Q)-hi))
                            for word, (lo, hi) in zip(words, ideal)))
        results.append(words)
        probabilities.append(probability)
        intervals.append(ideal)
    _require(error <= EPSILON, "physical_implementation_error")
    return Evaluation(tuple(results), tuple(probabilities), tuple(intervals), error, N)
