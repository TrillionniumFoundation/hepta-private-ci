"""Independent saved-row relations and hand anchors; no candidate imports."""
from fractions import Fraction as F
from .q_points import require, integer

Q = 1 << 24


def fraction(pair):
    require(type(pair) in (tuple, list) and len(pair) == 2, "ROW_RATIO")
    n, d = map(integer, pair)
    require(d > 0, "ROW_DENOMINATOR")
    value = F(n, d)
    require((value.numerator, value.denominator) == (n, d), "ROW_RATIO_CANONICAL")
    return value


def inspect_record(record):
    require(type(record) is dict and record["schema"] == "unsmoothed-head-probability-row.v1",
            "ROW_RECORD_SCHEMA")
    words, counts, probabilities = (record["source_binary64_words"],
        record["counts"], record["probabilities"])
    require(type(words) is tuple and 2 <= len(words) <= 256
        and type(counts) is tuple and len(counts) == len(words)
        and type(probabilities) is tuple and len(probabilities) == len(words), "ROW_AXES")
    require(all(type(w) is str and len(w) == 16 and all(
        c in "0123456789abcdef" for c in w) for w in words), "ROW_WORDS")
    require(all(type(n) is int and 2340 <= n <= Q for n in counts)
        and sum(counts) == Q and record["denominator"] == Q, "ROW_COUNTS")
    require(tuple(fraction(p) for p in probabilities) == tuple(F(n, Q) for n in counts),
            "ROW_PROBABILITIES")
    require(record["common_unit_exponent"] == -1074
        and fraction(record["normalized_input_gate"]) == F(1, 7168)
        and fraction(record["uniform_alpha"]) == 0
        and fraction(record["probability_floor"]) == F(585, 1 << 22),
        "NO_RESMMOOTHING_AND_FLOOR")
    require(fraction(record["probability_error_inf_bound"]) == F(1, Q)
        and fraction(record["probability_error_l1_bound"]) == F(len(words), Q)
        and fraction(record["probability_error_tv_bound"]) == F(len(words), 2 * Q)
        and fraction(record["mixture_log_error_bound"]) == F(1, 2340), "ROW_BOUND_FIELDS")
    require(record["source_authentication"] is False
        and record["producer_error_bound"] is None
        and record["ideal_head_error_bound"] is None
        and record["natural_calibration_error_bound"] is None
        and record["execution_permission"] == "DENY_ALL", "ROW_UNKNOWN_SCOPE")
    require(0 <= record["remainder_increments"] < len(words)
        and record["remainder_tie_rule"] ==
        "descending exact remainder; lower input index first", "ROW_TIE_SCOPE")
    return record


def match_return(value, record):
    inspect_record(record)
    require(value.source_words == record["source_binary64_words"]
        and value.exact_source_sum == fraction(record["exact_source_sum"])
        and str(value.source_common_units_sum) == record["source_common_units_sum"]
        and value.counts == record["counts"]
        and value.probabilities == tuple(fraction(p) for p in record["probabilities"])
        and value.remainder_increments == record["remainder_increments"]
        and dict(value.work_items) == record["work"], "TYPED_RETURN_WORK_ROW_LINK")


def match_reference(record, reference):
    inspect_record(record)
    require(record["source_binary64_words"] == reference["source_words"]
        and fraction(record["exact_source_sum"]) == reference["exact_source_sum"]
        and record["counts"] == reference["counts"]
        and tuple(fraction(p) for p in record["probabilities"]) == reference["probabilities"],
        "INDEPENDENT_COMPLETE_ROW")
    source_units = reference["exact_source_sum"] * (1 << 1074)
    require(source_units.denominator == 1
        and str(source_units.numerator) == record["source_common_units_sum"],
        "COMMON_UNIT_SOURCE_SUM")
    require(record["remainder_increments"] == len(reference["increment_order"]),
            "INDEPENDENT_REMAINDER_INCREMENT_COUNT")
    exact, rounded = reference["exact_normalized"], reference["probabilities"]
    require(sum(exact, F(0)) == 1 and all(p >= F(1, 7168) for p in exact),
            "INDEPENDENT_NORMALIZED_GATE")
    errors = tuple(abs(x - y) for x, y in zip(exact, rounded))
    require(max(errors) <= F(1, Q) and sum(errors, F(0)) <= F(len(exact), Q),
            "EXACT_ROW_ERROR_BOUNDS")
    require(2340 * 7168 <= Q and min(rounded) >= F(2340, Q),
            "LOG_LIPSCHITZ_PREMISES")
    return dict(passed=True, labels=len(exact), maximum_error=str(max(errors)),
        l1_error=str(sum(errors, F(0))), log_bound="1/2340",
        logarithm_calls=0, source_authentication=False)


def anchors(name, record):
    counts, total = record["counts"], fraction(record["exact_source_sum"])
    if name == "P01_256_ones":
        require(counts == (65536,) * 256 and total == 256, "P01_EXACT")
    elif name == "P02_gate_equality":
        require(counts == (2341,) * 146 + (2340,) * 109 + (16180370,)
            and total == F(7, 8), "P02_EXACT_GATE_TIE")
    elif name == "P04_subnormal_scale":
        require(counts == (65536,) * 256 and total == F(1, 1 << 1066), "P04_SUBNORMAL")
    elif name == "P05_subnormal_nonuniform":
        require(total == F(98432, 1 << 1074), "P05_SUBNORMAL_SUM")
    elif name == "P06_two_labels":
        require(counts == (2341, 16774875), "P06_TWO_LABELS")
    elif name == "P07_three_labels":
        require(counts == (2796203, 5592405, 8388608) and total == F(3, 2), "P07_THREE_LABELS")
    elif name == "P08_255_ties":
        require(counts == (65794,) + (65793,) * 254 and total == 255, "P08_STABLE_TIE")
