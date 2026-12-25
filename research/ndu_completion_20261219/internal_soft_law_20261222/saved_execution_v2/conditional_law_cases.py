"""Eight narrow, unexecuted source oracles for the conditional fold only."""
import struct
from fractions import Fraction as F
from conditional_law_inputs import visible_bits, COUNTS, ROOT_DEN
from conditional_law_fold import mix5, gate, decomposition, dyadic, attach_conditional, TV
from saved_law_catalog import vertices

NAMES = (
    "state_counts_apply_inside_each_context",
    "same_mu_difference_precedes_support",
    "saved_normalized_and_raw_MAC_are_independent_gates",
    "visible_column_reads_original_f32_words",
    "nonbinary_visible_word_is_rejected",
    "capture_and_law_intervals_remain_separate",
    "non_dyadic_saved_field_is_rejected",
    "attached_partial_error_survives_and_cannot_repeat",
)


def rejected(function, code):
    try:
        function()
    except ValueError as error:
        assert str(error) == code, (str(error), code)
    else:
        raise AssertionError("expected_rejection:" + code)


def case0():
    zero, two = (F(0),) * 5, (F(2),) * 5
    # Mean/full values are anticorrelated with the two already-visible states.
    average = (mix5(0, zero, two)[0] + mix5(1, two, zero)[0]) / 2
    assert average == F(3527918890, ROOT_DEN)
    # Averaging each complete policy first loses the state/value correlation.
    assert average != F(1)
    assert COUNTS[0] == (ROOT_DEN, 0) and all(sum(c) == ROOT_DEN for c in COUNTS)


def case1():
    base = [F(0), F(1)] + [F(0)] * 510
    candidate = [F(1), F(0)] + [F(0)] * 510
    assert max(vertices(candidate)) - max(vertices(base)) == 0
    assert max(vertices([a - b for a, b in zip(candidate, base)])) == F(1, 512)


def case2():
    # Comparator-level inputs deliberately separate the two columns.
    row = (F(-1), F(-1), F(-1), F(1, 1 << 60), F(0))
    result = gate([row] * 512, tuple(range(512)))
    assert result["first_four_nonpositive"] is False
    assert result["raw_MAC_nonpositive"] is True
    row = (F(-1), F(-1), F(-1), F(0), F(1))
    result = gate([row] * 512, tuple(range(512)))
    assert result["first_four_nonpositive"] is True
    assert result["raw_MAC_nonpositive"] is False


def two_visible_rows(second_word):
    raw = bytearray(2 * 128 * 4)
    struct.pack_into("<I", raw, (128 + 64) * 4, second_word)
    return bytes(raw)


def case3():
    # No ID, target label, policy output or hidden leaf is accepted by this helper.
    assert visible_bits(two_visible_rows(0x3f800000), 2) == (0, 1)


def case4():
    rejected(lambda: visible_bits(two_visible_rows(0x3f000000), 2),
             "visible_column_is_exact_binary_bit")


def case5():
    parts = decomposition(F(0), F(1), F(3), F(4), F(5), F(6))
    assert parts["capture_minus_old"] == (F(1), F(1))
    assert parts["products_minus_capture"] == (F(2), F(2))
    assert parts["normalized_nodes_minus_products"] == (F(1), F(2))
    assert parts["Q52_minus_normalized_nodes"] == (F(1), F(2))
    assert parts["direct_Q52_minus_old"] == (F(6), F(6))
    # Interval dependency enlarges the sum to [5,7]; it is not an exact point equality.
    assert sum(v[0] for k, v in parts.items() if k != "direct_Q52_minus_old") == 5
    assert sum(v[1] for k, v in parts.items() if k != "direct_Q52_minus_old") == 7
    assert TV == F(63, 2 * (1 << 52))  # No new 1/2^32 term for the already-fixed root.


def case6():
    rejected(lambda: dyadic(F(1, 3), 2148), "saved_dyadic_field_bound")


def case7():
    parent = {}
    def call():
        return attach_conditional(tuple(range(1078)), tuple(range(512)), {}, parent,
            old_tables={}, feature_raw=b"bad", q32_raw=b"", p_x=b"", c_x=b"",
            checkpoint=lambda: None)
    rejected(call, "fixed_input_bytes")
    saved = parent["conditional_catalog"]
    assert saved["complete"] is False and saved["first_error"]["message"] == "fixed_input_bytes"
    assert saved["hash_bytes_reserved"] == 0 and saved["new_law_row_calls"] == 0
    rejected(call, "conditional_fold_once")
    assert parent["conditional_catalog"] is saved


def run_cases():
    started, completed = [], []
    for name, function in zip(NAMES, (case0, case1, case2, case3, case4, case5, case6, case7)):
        started.append(name)
        function()
        completed.append(name)
    return dict(passed=True, started=started, completed=completed, cases=8,
                model_calls=0, quantizer_calls=0, old_qualifications_replayed=0)
