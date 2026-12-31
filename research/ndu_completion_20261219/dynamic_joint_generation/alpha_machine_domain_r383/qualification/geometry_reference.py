"""SOURCE_ONLY: independent exact-neighbor audit of the frozen geometry journal."""
from fractions import Fraction as Q

LAST = 0x3FF0000000000000


def fraction(row):
    if type(row) is not dict or set(row) != {"numerator", "denominator"}:
        raise ValueError("explicit rational record")
    n, d = row["numerator"], row["denominator"]
    if (type(n) is not str or type(d) is not str or
            len(n) > 1000 or len(d) > 1000):
        raise ValueError("bounded rational strings")
    out = Q(int(n), int(d))
    if str(out.numerator) != n or str(out.denominator) != d:
        raise ValueError("canonical reduced rational record")
    if max(abs(out.numerator).bit_length(), out.denominator.bit_length()) > 2050:
        raise ValueError("reference rational budget")
    return out


def decode(word):
    if type(word) is not int or not 0 <= word <= LAST:
        raise ValueError("unit word")
    exponent, tail = divmod(word, 2 ** 52)
    if exponent == 0:
        return Q(tail, 2 ** 52) * Q(1, 2 ** 1022)
    significand = Q(1) + Q(tail, 2 ** 52)
    return significand * Q(1, 2 ** (1023 - exponent))


def region(word):
    center = decode(word)
    left = Q(0) if word == 0 else (decode(word - 1) + center) / 2
    right = Q(1) if word == LAST else (center + decode(word + 1)) / 2
    return left, right, word == 0 or word % 2 == 0, word == LAST or word % 2 == 0


def inside(value, cell):
    l, r, lc, rc = cell
    return (l < value < r or
            value == l and lc and (value < r or rc) or
            value == r and rc and (l < value or lc))


def meet(first, second):
    l, r = max(first[0], second[0]), min(first[1], second[1])
    if l > r:
        return None
    lc = inside(l, first) and inside(l, second)
    rc = inside(r, first) and inside(r, second)
    if l == r and not (lc and rc):
        return None
    return l, r, lc, rc


def pair_region(first, second):
    b = region(second)
    both = meet(region(first), (1 - b[1], 1 - b[0], b[3], b[2]))
    return None if both is None else meet(both, (Q(0), Q(1), False, False))


def recorded_region(row):
    if type(row) is not dict or set(row) != {
            "lower", "upper", "lower_closed", "upper_closed"}:
        raise ValueError("exact recorded region")
    if type(row["lower_closed"]) is not bool or type(row["upper_closed"]) is not bool:
        raise ValueError("exact closure flags")
    return (fraction(row["lower"]), fraction(row["upper"]),
            row["lower_closed"], row["upper_closed"])


def verify_round(row, expected_input, check):
    check(set(row) == {"input", "steps", "chosen_word", "chosen_hex",
                      "relation", "status"}, "complete round schema")
    check(fraction(row["input"]) == expected_input, "round input binding")
    steps = row["steps"]
    check(type(steps) is list and 1 <= len(steps) <= 62, "bounded complete prefix")
    low, high = 0, LAST
    for position, step in enumerate(steps):
        check(low < high, "no records after binary termination")
        check(set(step) == {"low_word", "high_word", "middle_word",
                           "middle_value", "middle_not_above_input"}, "step schema")
        check(int(step["low_word"]) == low and int(step["high_word"]) == high,
              "recorded interval equals preceding result")
        middle = (low + high + 1) // 2
        check(int(step["middle_word"]) == middle, "integer middle position")
        value = decode(middle)
        check(fraction(step["middle_value"]) == value, "independent word decode")
        comparison = value <= expected_input
        check(type(step["middle_not_above_input"]) is bool
              and step["middle_not_above_input"] == comparison, "exact comparison")
        if comparison:
            low = middle
        else:
            high = middle - 1
        check(decode(low) <= expected_input, "floor lower invariant")
        check(high == LAST or expected_input < decode(high + 1),
              "floor upper invariant")
    check(low == high, "binary prefix actually terminates")
    base = decode(low)
    if base == expected_input:
        selected, relation = low, "EXACT_WORD"
    else:
        check(low < LAST, "neighbor exists above nonexact input")
        distance_left = expected_input - base
        distance_right = decode(low + 1) - expected_input
        if distance_left < distance_right:
            selected, relation = low, "BELOW_MIDPOINT"
        elif distance_left > distance_right:
            selected, relation = low + 1, "ABOVE_MIDPOINT"
        else:
            selected = low + low % 2
            relation = "TIE_TO_EVEN"
    check(int(row["chosen_word"]) == selected, "independent nearest neighbor")
    check(row["chosen_hex"] == f"{selected:016x}", "hex/decimal identity")
    check(row["relation"] == relation and row["status"] == "COMPLETE",
          "tie direction and complete status")
    check(inside(expected_input, region(selected)), "neighbor midpoint membership")
    return {"selected_hex": f"{selected:016x}", "steps": len(steps),
            "relation": relation, "prefix_complete": True}


def verify_normal(spec, result, journal, check):
    x = fraction(spec["input"])
    check(result["status"] == "EXACT_RNE_GEOMETRY_ONLY", "limited result status")
    check(journal["status"] == "COMPLETE_GEOMETRY_ONLY", "complete geometry journal")
    check(journal["rounds_started"] == journal["rounds_completed"] == 2
          and len(journal["rounds"]) == 2, "two independent complete rounds")
    audits = [verify_round(journal["rounds"][0], x, check),
              verify_round(journal["rounds"][1], 1-x, check)]
    first = int(spec["first_word_hex"], 16)
    second = int(spec["second_word_hex"], 16)
    check([a["selected_hex"] for a in audits] ==
          [spec["first_word_hex"], spec["second_word_hex"]], "frozen expected words")
    check(result["first_word_hex"] == spec["first_word_hex"]
          and result["second_word_hex"] == spec["second_word_hex"],
          "result/round words agree")
    check(fraction(result["first_word_value"]) == decode(first)
          and fraction(result["second_word_value"]) == decode(second),
          "result word values")
    zero = [x == 0, x == 1]
    check(result["exact_zero_flags"] == spec["exact_zero_flags"] == zero,
          "pre-round exact-zero flags")
    cell = (x, x, True, True) if any(zero) else pair_region(first, second)
    check(cell is not None, "nonempty independent pair region")
    check(recorded_region(result["cell"]) == recorded_region(spec["cell"]) == cell,
          "all exact endpoints and closure flags")
    representative = fraction(result["representative"])
    check(representative == (cell[0] + cell[1]) / 2 and inside(representative, cell),
          "exact representative with correct open boundaries")
    check(inside(x, cell), "original input in region")
    check(inside(representative, region(first))
          and inside(1-representative, region(second)), "representative same words")
    check(journal["word_bisection_steps"] == sum(a["steps"] for a in audits)
          <= 124, "total retained binary work")
    check(result["original_logit_absolute_limit"] == 32, "unchanged stated log limit")
    check(result["runtime_RNE_and_determinism_contract_required"] is True,
          "runtime contract remains external")
    check(all(result[key] is False for key in (
          "actual_numerical_admission_established", "original_model_evaluated",
          "strict_risk_H_value_established", "resource_readiness_established")),
          "no unsupported runtime claims")
    if "exact_word_sum" in spec:
        check(decode(first) + decode(second) == fraction(spec["exact_word_sum"]),
              "independently rounded sum is not assumed one")
    return {"rounds": audits, "word_bisection_steps": sum(a["steps"] for a in audits),
            "runtime_conversion_qualified": False}
