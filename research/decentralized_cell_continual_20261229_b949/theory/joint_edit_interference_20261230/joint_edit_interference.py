"""Exact finite batch arithmetic for one frozen quadratic objective.

This research helper selects among supplied integer-word edit subsets. It does
not authenticate objectives, sample independence, costs, ownership or useful
work. A runtime must bind all those inputs before using the returned words.
"""
from dataclasses import dataclass
from fractions import Fraction as F

MAX_DIM = 16
MAX_EDITS = 8
MAX_BITS = 256


def rational(value):
    if type(value) not in (int, F):
        raise ValueError("exact integer or Fraction required")
    value = F(value)
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError("input rational too large")
    return value


def dot(left, right):
    return sum((a * b for a, b in zip(left, right)), F(0))


def multiply(matrix, vector):
    return tuple(dot(row, vector) for row in matrix)


def positive_semidefinite(matrix):
    """Exact symmetric Schur elimination; zero pivots require zero columns."""
    work = [list(row) for row in matrix]
    for k in range(len(work)):
        pivot = work[k][k]
        if pivot < 0:
            return False
        if pivot == 0:
            if any(work[i][k] != 0 for i in range(k + 1, len(work))):
                return False
            continue
        for i in range(k + 1, len(work)):
            for j in range(i, len(work)):
                work[i][j] -= work[i][k] * work[j][k] / pivot
                work[j][i] = work[i][j]
    return True


@dataclass(frozen=True)
class JointSelection:
    mask: int
    words: tuple
    quadratic_gain: F
    cost_upper_bound: F
    conservative_incremental_gain: F
    common_cost_upper_bound: F
    conservative_total_gain: F
    single_edit_gains: tuple
    interaction_matrix: tuple
    feasible_masks: int
    word_range_refusals: int


def select_joint_edits(matrix, linear, baseline_words, edit_words,
                       cost_upper_bounds, *, common_cost_upper_bound,
                       scale=1 << 24,
                       minimum_word=-(1 << 31), maximum_word=(1 << 31) - 1):
    """Maximize an exact lower bound over at most 256 supplied subsets.

    J(w) = w.T A w / 2 - b.T w; integer words represent w * scale.
    Every edit is a delta from the SAME baseline, coordinates and objective.
    The full mask-indexed cost table bounds subset-dependent incremental
    cost. Its empty subset has zero incremental cost. The explicit common
    cost must include all shared search, failed proposals and evaluation;
    it is charged even when the empty subset wins. Both use J's units.
    Neither a quadratic decrease nor this selector grants model/PoUW quality.
    """
    if type(scale) is not int or not 1 <= scale <= 1 << 32:
        raise ValueError("invalid common scale")
    if (type(minimum_word) is not int or type(maximum_word) is not int
            or not -(1 << 63) <= minimum_word <= 0 <= maximum_word < 1 << 63):
        raise ValueError("invalid word interval")
    baseline = tuple(baseline_words)
    size = len(baseline)
    if not 1 <= size <= MAX_DIM:
        raise ValueError("invalid dimension")
    if any(type(x) is not int or not minimum_word <= x <= maximum_word
           for x in baseline):
        raise ValueError("baseline word out of range")
    a = tuple(tuple(rational(v) for v in row) for row in matrix)
    b = tuple(rational(v) for v in linear)
    if len(a) != size or any(len(row) != size for row in a) or len(b) != size:
        raise ValueError("objective dimension mismatch")
    if any(a[i][j] != a[j][i] for i in range(size) for j in range(size)):
        raise ValueError("objective matrix must be symmetric")
    if not positive_semidefinite(a):
        raise ValueError("objective matrix must be positive semidefinite")
    edits = tuple(tuple(row) for row in edit_words)
    count = len(edits)
    if count > MAX_EDITS:
        raise ValueError("too many concurrent edit candidates")
    if any(len(row) != size or any(type(x) is not int or abs(x) >= 1 << 64
                                   for x in row) for row in edits):
        raise ValueError("invalid edit delta words")
    if any(not any(row) for row in edits) or len(set(edits)) != count:
        raise ValueError("zero or exact duplicate edit payload")
    costs = tuple(rational(v) for v in cost_upper_bounds)
    if len(costs) != 1 << count or costs[0] != 0 or any(v < 0 for v in costs):
        raise ValueError("complete nonnegative incremental cost table required")
    common_cost = rational(common_cost_upper_bound)
    if common_cost < 0:
        raise ValueError("common cost must be nonnegative")
    w = tuple(F(x, scale) for x in baseline)
    deltas = tuple(tuple(F(x, scale) for x in row) for row in edits)
    gradient = tuple(x - y for x, y in zip(multiply(a, w), b))
    products = tuple(multiply(a, delta) for delta in deltas)
    interaction = tuple(tuple(dot(left, right) for right in products)
                        for left in deltas)
    singles = tuple(-dot(gradient, delta) - interaction[i][i] / 2
                    for i, delta in enumerate(deltas))
    best = (F(0), F(0), 0, 0)
    best_mask, best_words, best_gain = 0, baseline, F(0)
    feasible = refused = 0
    for mask in range(1 << count):
        selected = tuple(i for i in range(count) if mask & (1 << i))
        words = tuple(baseline[j] + sum(edits[i][j] for i in selected)
                      for j in range(size))
        if any(not minimum_word <= x <= maximum_word for x in words):
            refused += 1
            continue
        feasible += 1
        gain = sum((singles[i] for i in selected), F(0))
        gain -= sum((interaction[i][j] for i in selected for j in selected if i < j), F(0))
        net = gain - costs[mask]
        key = (net, -costs[mask], -len(selected), -mask)
        if key > best:
            best, best_mask, best_words, best_gain = key, mask, words, gain
    return JointSelection(best_mask, best_words, best_gain, costs[best_mask],
                          best[0], common_cost, best[0] - common_cost,
                          singles, interaction, feasible, refused)
