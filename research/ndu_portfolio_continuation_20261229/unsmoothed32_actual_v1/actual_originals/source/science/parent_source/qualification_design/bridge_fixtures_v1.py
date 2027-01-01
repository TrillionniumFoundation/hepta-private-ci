"""Fixed24 row calls; no construction or invocation has been executed."""
from dataclasses import dataclass
from unsmoothed_head_probability_bridge_v1 import quantize_words


@dataclass(frozen=True)
class BridgeCase:
    name: str
    words: object
    expected_exception: str | None = None
    expected_code: str | None = None
    checkpoint_mode: str = "normal"
    work_seed: tuple = ()


class PlannedCheckpointStop(TimeoutError):
    """A fixed synthetic callback interruption, not an elapsed-time observation."""


def _normal_word(numerator, power):
    """Exact frozen-fixture dyadic encoding; no host float conversion."""
    if type(numerator) is not int or not 0 < numerator <= (1 << power):
        raise ValueError("fixed positive dyadic fixture required")
    bits = numerator.bit_length()
    exponent = bits - 1 - power
    if bits > 53 or not -1022 <= exponent <= 0:
        raise ValueError("normal exact fixture range")
    significand = numerator << (53 - bits)
    raw = ((exponent + 1023) << 52) | (significand - (1 << 52))
    return format(raw, "016x")


def cases():
    one, zero = "3ff0000000000000", "0000000000000000"
    low = _normal_word(1, 13)
    boundary = (low,) * 255 + (_normal_word(6913, 13),)
    just_above = (low,) * 255 + (_normal_word(6912, 13),)
    small = tuple(_normal_word(i, 2) for i in (1, 2, 3))
    positive = (
        BridgeCase("P01_256_ones", (one,) * 256),
        BridgeCase("P02_gate_equality", boundary),
        BridgeCase("P03_gate_strict", just_above),
        BridgeCase("P04_subnormal_scale", ("0000000000000001",) * 256),
        BridgeCase("P05_subnormal_nonuniform", tuple(format(i, "016x") for i in range(257, 513))),
        BridgeCase("P06_two_labels", (low, _normal_word(7167, 13))),
        BridgeCase("P07_three_labels", small),
        BridgeCase("P08_255_ties", (one,) * 255),
    )
    negative = (
        BridgeCase("R01_list_axis", [one, one], "BridgeError", "ROW_AXIS"),
        BridgeCase("R02_short_axis", (one,), "BridgeError", "ROW_AXIS"),
        BridgeCase("R03_long_axis", (one,) * 257, "BridgeError", "ROW_AXIS"),
        BridgeCase("R04_uppercase", ("3FF0000000000000", one), "BridgeError", "WORD_FORMAT"),
        BridgeCase("R05_nan", ("7ff8000000000000", one), "BridgeError", "WORD_DOMAIN"),
        BridgeCase("R06_infinity", ("7ff0000000000000", one), "BridgeError", "WORD_DOMAIN"),
        BridgeCase("R07_negative_zero", ("8000000000000000", one), "BridgeError", "WORD_DOMAIN"),
        BridgeCase("R08_above_one", ("3ff0000000000001", one), "BridgeError", "WORD_DOMAIN"),
        BridgeCase("R09_zero_sum", (zero, zero), "BridgeError", "ZERO_SOURCE_MASS"),
        BridgeCase("R10_zero_coordinate", (zero, one), "BridgeError", "NORMALIZED_INPUT_FLOOR"),
        BridgeCase("R11_below_gate", (low,) * 255 + (_normal_word(6914, 13),),
                   "BridgeError", "NORMALIZED_INPUT_FLOOR"),
        BridgeCase("R12_missing_checkpoint", small, "BridgeError", "CHECKPOINT_REQUIRED", "missing"),
        BridgeCase("R13_nonempty_work", small, "TypeError", None, "normal", (("prior", 1),)),
        BridgeCase("R14_first_checkpoint", small, "PlannedCheckpointStop", None, "first"),
        BridgeCase("R15_final_checkpoint", small, "PlannedCheckpointStop", None, "final"),
        BridgeCase("R16_nonword", (1, one), "BridgeError", "WORD_FORMAT"),
    )
    return positive + negative


def invoke(case, *, work, checkpoint):
    """Exactly one candidate call. A future runner owns persistence and the clock."""
    if type(case) is not BridgeCase or type(work) is not dict or work:
        raise TypeError("fixed case and fresh external work required")
    work.update(case.work_seed)
    entries = 0

    def callback():
        nonlocal entries
        entries += 1
        checkpoint()
        if case.checkpoint_mode == "first" and entries == 1:
            raise PlannedCheckpointStop("PREDECLARED_FIRST_CHECKPOINT")
        if case.checkpoint_mode == "final" and work.get("stage") == "row_final":
            raise PlannedCheckpointStop("PREDECLARED_FINAL_CHECKPOINT")

    selected = None if case.checkpoint_mode == "missing" else callback
    return quantize_words(case.words, work=work, checkpoint=selected)
