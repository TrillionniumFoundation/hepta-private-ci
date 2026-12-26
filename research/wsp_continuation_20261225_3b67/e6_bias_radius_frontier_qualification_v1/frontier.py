"""Exact radius-constrained selection from a complete stopping-event curve.

Pure reference functions. No data access, models, graph evaluation, parameter
writes or adoption. The caller supplies a separately verified full curve and
the whole-domain continuation-rank proof status.
"""
from fractions import Fraction as F

from rn64_reference import ContractError, _word, decode_word, add_words

SIGN = 1 << 63
MAX_CELLS = 4096
POOL_BITS = 262144
CELL_KEYS = {"word_start", "word_end_exclusive", "mean", "risk", "calls", "J", "atoms"}


def need(value, message):
    if not value:
        raise ContractError(message)


def bounded(value):
    need(type(value) is F and max(abs(value.numerator).bit_length(),
                                 value.denominator.bit_length()) <= POOL_BITS,
         "bounded exact Fraction required")
    return value


def checked_inputs(old_bias3, exponent, cells, radius_word, ranks_proved):
    need(type(old_bias3) is tuple and len(old_bias3) == 3, "three original bias words required")
    original = tuple(decode_word(_word(w)) for w in old_bias3)
    need(type(exponent) is int and 0 <= exponent <= 1020, "scale exponent in [0,1020]")
    need(all(abs(v) <= 1 << exponent for v in original), "all original biases bounded by A")
    radius_word = _word(radius_word)
    need(not radius_word & SIGN, "canonical nonnegative radius word required")
    radius = decode_word(radius_word)
    need(type(ranks_proved) is bool, "explicit whole-domain rank status required")
    maximum_word = (exponent + 1026) << 52
    need(type(cells) is tuple and 1 <= len(cells) <= MAX_CELLS, "bounded complete curve tuple required")
    next_word = 0
    for cell in cells:
        need(type(cell) is dict and set(cell) == CELL_KEYS, "exact curve cell schema")
        left, right = cell["word_start"], cell["word_end_exclusive"]
        need(type(left) is int and type(right) is int
             and left == next_word and left < right <= maximum_word + 1,
             "contiguous nonempty curve cells starting at zero")
        mean, risk, calls, objective = (bounded(cell[k]) for k in ("mean", "risk", "calls", "J"))
        need(-3 <= mean <= 1 and -1 <= risk <= 3 and 1 <= calls <= 7,
             "bounded terminal reward, tail loss, and calls")
        need(objective == mean - risk / 4 - calls / 100, "original NDU objective identity")
        need(type(cell["atoms"]) is int and 1 <= cell["atoms"] <= 65536, "bounded positive atom count")
        next_word = right
    need(next_word == maximum_word + 1, "complete closed parameter domain")
    return original, radius, maximum_word


def distance_at(old_bias3, parameter_word, counts):
    """Exact distance of stored RN biases, not the rounded ideal displacement."""
    need(type(old_bias3) is tuple and len(old_bias3) == 3, "three original bias words required")
    old = tuple(decode_word(_word(w)) for w in old_bias3)
    parameter_word = _word(parameter_word)
    need(not parameter_word & SIGN, "canonical nonnegative parameter word required")
    new = []
    for word in old_bias3:
        counts["bias_RN_add_attempts"] += 1
        shifted = add_words(word, parameter_word ^ SIGN)
        counts["bias_RN_add_returns"] += 1
        new.append(shifted)
    square = sum(((decode_word(w) - before) ** 2 for w, before in zip(new, old)), F())
    counts["exact_three_bias_distances_completed"] += 1
    return tuple(new), square


def choose(old_bias3, exponent, cells, radius_word, ranks_proved, counts):
    """Globally best curve cell within the exact stored-weight radius.

Every complete curve is validated first. An unproved rank status permits no
executable candidate. With a proof, evaluate ordered left endpoints until the
first infeasible one: exact stored-weight distance is nondecreasing in t.
Equal objective values keep the smallest parameter word.
"""
    counts["selection_attempts"] += 1
    original, radius, maximum = checked_inputs(old_bias3, exponent, cells, radius_word, ranks_proved)
    if not ranks_proved:
        counts["rank_unproved_refusals"] += 1
        return {"status": "PROJECTED_ONLY", "selected": None, "candidate_authorized": False,
                "full_curve_cells_validated": len(cells), "maximum_parameter_word": maximum,
                "quality_or_implementation_equivalence_proved": False}
    best = None
    previous_square = F(-1)
    first_infeasible = None
    feasible_count = 0
    for index, cell in enumerate(cells):
        word = cell["word_start"]
        new, square = distance_at(old_bias3, word, counts)
        need(square >= previous_square, "stored-bias distance monotonicity")
        previous_square = square
        if square > radius * radius:
            first_infeasible = {"cell_index": index, "word_start": word,
                                "distance_squared": square, "new_bias3_words": new}
            break
        feasible_count += 1
        if best is None or cell["J"] > best["cell"]["J"]:
            best = {"cell_index": index, "parameter_word": word, "new_bias3_words": new,
                    "distance_squared": square, "cell": dict(cell)}
    need(best is not None and feasible_count >= 1, "zero-parameter baseline remains feasible")
    counts["selections_completed"] += 1
    return {"status": "COMPLETE_CURVE_RADIUS_OPTIMUM", "selected": best,
            "candidate_authorized": False, "radius_word": radius_word,
            "radius_squared": radius * radius, "original_bias3_words": old_bias3,
            "feasible_left_endpoints": feasible_count, "first_infeasible_left_endpoint": first_infeasible,
            "full_curve_cells_validated": len(cells), "maximum_parameter_word": maximum,
            "objective_improvement_from_zero": best["cell"]["J"] - cells[0]["J"],
            "tie_rule": "maximal exact J, then smallest parameter word",
            "optimality_scope": "supplied full curve and specified separate-RN bias family",
            "quality_or_implementation_equivalence_proved": False}
