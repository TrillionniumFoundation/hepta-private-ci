"""Frozen synthetic menu: hand words plus an independent bisection control.

No random cases, actual checkpoint, hidden rows, graph PMFs or model calls.
Bisection shares the qualified RN primitives, not an independent backend.
"""
from fractions import Fraction
import threshold as direct
from rn64_reference import ContractError, decode_word, add_words

S = 1 << 63
ONE = 0x3FF0000000000000
HALF = 0x3FE0000000000000
TWO = 0x4000000000000000
P52, P53, P54, P55 = (971 << 52, 970 << 52, 969 << 52, 968 << 52)
BIG = (1020 + 1023) << 52
RUN_STATE = {"api_requests_started": 0, "bisection_predicates_started": 0, "rows": []}

# id, u, b, T, scale exponent, weak first word, strict first word.
# This literal menu contains hand-derived answers, not answers from the solver.
PAIRS = (
    ("unit_bias", 0, ONE, 0, 0, ONE, ONE + 1),
    ("unit_u", ONE, 0, 0, 0, ONE, ONE + 1),
    ("negative_u", S | ONE, 0, 0, 0, 0, 0),
    ("minsub_bias", 0, 1, 0, 0, 1, 2),
    ("minsub_u", 1, 0, 0, 0, 1, 2),
    ("positive_zeros", 0, 0, 0, 0, 0, 1),
    ("negative_zeros", S, S, S, 0, 0, 1),
    ("mixed_zeros", S, 0, 0, 0, 0, 1),
    ("unit_to_half_tie", 0, ONE, HALF, 0, HALF - 1, HALF + 1),
    ("two_adds_to_half_tie", HALF, HALF, HALF, 0, HALF - 1, HALF + 1),
    ("positive_bias_plateau", S | HALF, HALF, 0, 0, 0, P55 + 1),
    ("negative_bias_plateau", HALF, S | HALF, 0, 0, 0, P54 + 1),
    ("two_to_one_tie", 0, TWO, ONE, 1, ONE - 1, ONE + 1),
    ("rounding_counterexample_q2", ONE + 1, S | ONE, 0, 1,
     P53 + 1, P52 | (1 << 51)),
    ("rounding_counterexample_q1", 0, P52, 0, 0, P52, P52 + 1),
    ("maximum_scale_cancellation", BIG, BIG, 0, 1020,
     BIG + (1 << 52), BIG + (1 << 52) + 1),
    ("subnormal_terminal", 0, 1, 1, 0, 0, 1),
    ("even_subnormal_terminal", 0, 3, 2, 0, 1, 2),
    ("maximum_scale_small_terminal", 0, BIG, ONE, 1020, BIG, BIG),
    ("already_strict_at_origin", 0, 0, ONE, 0, 0, 0),
)


def bisect_first(u, b, Tword, strict, exponent):
    """Search integer words using a separately written two-add predicate."""
    calls = 0
    T = decode_word(Tword)
    def predicate(t):
        nonlocal calls
        calls += 1
        RUN_STATE["bisection_predicates_started"] += 1
        changed = add_words(b, t | S)
        q = decode_word(add_words(u, changed))
        return q < T if strict else q <= T
    lo, hi = 0, (exponent + 1026) << 52
    if not predicate(hi):
        raise AssertionError("hand-domain endpoint did not terminate")
    while lo < hi:
        mid = (lo + hi) // 2
        if predicate(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo, calls


def run_fixed_menu():
    rows, api, refused = RUN_STATE["rows"], 0, 0
    conversion_count = verification_predicates = binary_predicates = 0
    state_pieces = 0
    def returned(name, function, args, expected):
        nonlocal api
        api += 1
        RUN_STATE["api_requests_started"] = api
        value = function(*args)
        if value != expected:
            raise AssertionError((name, value, expected))
        rows.append({"id": name, "returned": True})
    def rejected(name, function, args):
        nonlocal api, refused
        api += 1
        RUN_STATE["api_requests_started"] = api
        try:
            function(*args)
        except ContractError:
            refused += 1
            rows.append({"id": name, "refused": True})
            return
        raise AssertionError("required refusal missing: " + name)
    for name, u, b, terminal, exponent, weak, strict_word in PAIRS:
        for strict, expected in ((False, weak), (True, strict_word)):
            api += 1
            RUN_STATE["api_requests_started"] = api
            value = direct.single_threshold(u, b, terminal, strict, exponent)
            other, queries = bisect_first(u, b, terminal, strict, exponent)
            if value["threshold_word"] != expected or other != expected:
                raise AssertionError((name, strict, value["threshold_word"], other, expected))
            conversion_count += value["rn_fraction_conversions"]
            verification_predicates += value["verification_predicates"]
            binary_predicates += queries
            rows.append({"id": name + (":strict" if strict else ":weak"),
                         "threshold_hex": f"{expected:016x}",
                         "direct": value, "bisection_predicates": queries})
    for name, u3, b3, terminal, winner, legal, exponent, expected in (
        ("state_all", (0,0,0), (ONE, HALF, P52), 0, 0, (1,2,3), 0, ONE),
        ("state_mask", (0,0,0), (ONE, HALF, P52), 0, 0, (2,3), 0, HALF),
        ("state_call_strict", (0,0,0), (ONE, HALF, P52), HALF, 4, (1,2,3), 0, HALF+1),
        ("state_put_strict", (0,0,0), (ONE, HALF, P52), HALF, 5, (1,), 0, HALF+1),
    ):
        api += 1
        RUN_STATE["api_requests_started"] = api
        value = direct.state_threshold(u3,b3,terminal,winner,legal,exponent)
        if value["threshold_word"] != expected:
            raise AssertionError((name,value["threshold_word"],expected))
        state_pieces += len(value["pieces"])
        conversion_count += sum(r["rn_fraction_conversions"] for r in value["pieces"])
        verification_predicates += sum(r["verification_predicates"] for r in value["pieces"])
        rows.append({"id": name,"threshold_hex":f"{expected:016x}","direct":value})
    for name, function, args, expected in (
        ("succ_poszero", direct.successor, (0,), 1),
        ("succ_negzero", direct.successor, (S,), 1),
        ("pred_poszero", direct.predecessor, (0,), S|1),
        ("pred_negzero", direct.predecessor, (S,), S|1),
        ("succ_negmin", direct.successor, (S|1,), 0),
        ("pred_posmin", direct.predecessor, (1,), 0),
        ("floor_zero_closed", direct.floor_bound, (Fraction(0),True), 0),
        ("floor_zero_open", direct.floor_bound, (Fraction(0),False), S|1),
        ("floor_half_min", direct.floor_bound, (Fraction(1,1<<1075),True), 0),
        ("floor_negative_half_min", direct.floor_bound, (-Fraction(1,1<<1075),True), S|1),
        ("floor_one_open", direct.floor_bound, (Fraction(1),False), ONE-1),
        ("ceil_zero_closed", direct.ceil_nonnegative_bound, (Fraction(0),True), (0,0)),
        ("ceil_zero_open", direct.ceil_nonnegative_bound, (Fraction(0),False), (1,1)),
        ("ceil_negative", direct.ceil_nonnegative_bound, (-Fraction(1),False), (0,0)),
        ("ceil_half_min", direct.ceil_nonnegative_bound, (Fraction(1,1<<1075),True), (1,1)),
        ("ceil_one_open", direct.ceil_nonnegative_bound, (Fraction(1),False), (ONE+1,1)),
    ):
        returned(name,function,args,expected)
    for name, words, expected in (
        ("scale_zero", [0,S], 0),
        ("scale_one", [ONE,S|ONE], 0),
        ("scale_above_one", [ONE+1], 1),
        ("scale_two", [TWO], 1),
        ("scale_min", [1,S|1], 0),
        ("scale_maximum", [BIG,S|BIG], 1020),
    ):
        returned(name,direct.scale_exponent,(words,),expected)
    for name, function, args in (
        ("word_bool", direct.single_threshold, (True,0,0,False,0)),
        ("word_nan", direct.single_threshold, (0x7FF8000000000000,0,0,False,0)),
        ("word_inf", direct.single_threshold, (0,0x7FF0000000000000,0,False,0)),
        ("strict_integer", direct.single_threshold, (0,0,0,0,0)),
        ("negative_T", direct.single_threshold, (0,0,S|1,False,0)),
        ("T_above_one", direct.single_threshold, (0,0,ONE+1,False,0)),
        ("e_bool", direct.single_threshold, (0,0,0,False,True)),
        ("e_negative", direct.single_threshold, (0,0,0,False,-1)),
        ("e_too_large", direct.single_threshold, (0,0,0,False,1021)),
        ("u_exceeds_scale", direct.single_threshold, (TWO,0,0,False,0)),
        ("b_exceeds_scale", direct.single_threshold, (0,TWO,0,False,0)),
        ("negative_parameter", direct.specified_q, (0,0,S)),
        ("no_successor", direct.successor, (direct.MAX_POS,)),
        ("no_predecessor", direct.predecessor, (S|direct.MAX_POS,)),
        ("floor_nonfraction", direct.floor_bound, (0,True)),
        ("floor_not_bool", direct.floor_bound, (Fraction(0),1)),
        ("ceil_extent", direct.ceil_nonnegative_bound, (Fraction(1<<8192),True)),
        ("scale_empty", direct.scale_exponent, ([],)),
        ("scale_overflow", direct.scale_exponent, ([BIG+1],)),
        ("state_shape", direct.state_threshold, ([0,0,0],(0,0,0),0,0,(1,),0)),
        ("state_winner_bool", direct.state_threshold, ((0,0,0),(0,0,0),0,False,(1,),0)),
        ("state_empty_legal", direct.state_threshold, ((0,0,0),(0,0,0),0,0,(),0)),
        ("state_duplicate_legal", direct.state_threshold, ((0,0,0),(0,0,0),0,0,(1,1),0)),
        ("state_unsorted_legal", direct.state_threshold, ((0,0,0),(0,0,0),0,0,(2,1),0)),
        ("state_stop_nonzero", direct.state_threshold, ((0,0,0),(0,0,0),ONE,0,(1,),0)),
        ("state_stop_negzero", direct.state_threshold, ((0,0,0),(0,0,0),S,0,(1,),0)),
        ("state_call_zero", direct.state_threshold, ((0,0,0),(0,0,0),0,4,(1,),0)),
    ):
        rejected(name,function,args)
    expected_api = 40 + 4 + 16 + 6 + 27
    if api != expected_api or refused != 27 or state_pieces != 9:
        raise AssertionError(("fixed menu accounting",api,refused,state_pieces))
    return {
        "passed":True,"api_requests":api,"returned":api-refused,"refused":refused,
        "hand_single_threshold_cases":40,"state_intersection_cases":4,
        "state_internal_single_thresholds":state_pieces,
        "direct_threshold_fraction_conversions":conversion_count,
        "separate_helper_fraction_conversions":8,
        "total_direct_and_helper_fraction_conversions":conversion_count+8,
        "direct_threshold_verification_predicates":verification_predicates,
        "direct_threshold_verification_rn_additions":2*verification_predicates,
        "independent_bisection_predicates":binary_predicates,
        "independent_bisection_rn_additions":2*binary_predicates,
        "direct_search_queries":0,"rows":rows,
        "model_calls":0,"native_calls":0,"Core_calls":0,"parameter_writes":0,
        "actual_rows_read":0,"graph_PMFs":0,"TRAIN_or_TEST_access":False,
        "shared_RN_primitive_not_independent_backend":True,
    }
