"""Twenty fixed tests of the complete byte-axis integer bridge; no execution on import."""
ZERO = "0000000000000000"
ONE = "3ff0000000000000"


def row(pairs):
    values = [ZERO] * 256
    for index, word in pairs:
        values[index] = word
    return tuple(values)


def cases():
    uniform = (ONE,) * 256
    seven = (0, 3, 63, 64, 127, 128, 255)
    positive = [
        ("P01_uniform_unnormalized", uniform),
        ("P02_one_hot", row(((255, ONE),))),
        ("P03_min_subnormal", row(((0, "0000000000000001"),))),
        ("P04_normal_boundary", row(((0, "000fffffffffffff"),
            (1, "0010000000000000"), (127, "0010000000000001")))),
        ("P05_dynamic_range", row(((0, ONE), (7, "3fe0000000000000"),
            (33, "3cb0000000000000"), (65, "0010000000000000"),
            (255, "0000000000000001")))),
        ("P06_seven_tied_remainders", row(tuple((i, ONE) for i in seven))),
        ("P07_unbalanced_normalized", row(((0, "3fe0000000000000"),
            (1, "3fd0000000000000"), (2, "3fc0000000000000"),
            (255, "3fc0000000000000")))),
        ("P08_subnormal_ladder", tuple(format(i + 1, "016x") for i in range(256))),
    ]
    values = [dict(case_id=name, words=words, expected_error=None,
                   checkpoint_stop=None, initial_work={}, callback_callable=True)
              for name, words in positive]
    invalid = [
        ("R01_list_axis", list(uniform), "TypeError", None, {}, True),
        ("R02_short_axis", uniform[:-1], "TypeError", None, {}, True),
        ("R03_uppercase_word", row(((33, "3FF0000000000000"),)), "TypeError", None, {}, True),
        ("R04_nan_word", row(((7, "7ff8000000000000"),)), "ValueError", None, {}, True),
        ("R05_negative_zero", row(((7, "8000000000000000"), (9, ONE))), "ValueError", None, {}, True),
        ("R06_above_one", row(((7, "3ff0000000000001"),)), "ValueError", None, {}, True),
        ("R07_zero_mass", (ZERO,) * 256, "ValueError", None, {}, True),
        ("R08_no_callback", uniform, "TypeError", None, {}, False),
        ("R09_nonempty_work", uniform, "TypeError", None, {"preexisting": 1}, True),
        ("R10_first_checkpoint", uniform, "InjectedCheckpointStop", 1, {}, True),
        ("R11_final_checkpoint", uniform, "InjectedCheckpointStop", 289, {}, True),
        ("R12_integer_word", row(((33, 0), (255, ONE))), "TypeError", None, {}, True),
    ]
    values.extend(dict(case_id=name, words=words, expected_error=error,
        checkpoint_stop=stop, initial_work=work, callback_callable=callback)
        for name, words, error, stop, work, callback in invalid)
    if len(values) != 20 or len({x["case_id"] for x in values}) != 20:
        raise AssertionError("fixed case inventory")
    return values


def input_record(case):
    return dict(case_id=case["case_id"], axis_python_type=type(case["words"]).__name__,
        words=list(case["words"]), expected_error=case["expected_error"],
        checkpoint_stop=case["checkpoint_stop"], initial_work=dict(case["initial_work"]),
        callback_callable=case["callback_callable"])
