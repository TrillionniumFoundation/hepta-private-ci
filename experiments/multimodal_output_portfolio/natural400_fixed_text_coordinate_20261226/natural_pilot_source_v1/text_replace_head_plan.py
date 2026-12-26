"""Sufficient constant-character edit descriptor, no owner mutation.

This uses all94 consumed logit rows at ONE text position. It is not a
minimum-distance QP solution or a claim that one17-word row always suffices.
"""
from text_replace_distance import ASCII, MAX_BYTES


def constant_head_plan(position, code):
    if type(position) is not int or not 0 <= position < MAX_BYTES:
        raise ValueError("One actual input byte position0..62")
    if type(code) is not int or code not in ASCII:
        raise ValueError("One ASCII33..126 code")
    rows = tuple({
        "ascii": a, "flattened_output_row": position * 257 + a,
        "weight16": (0.0,) * 16, "bias": 4.0 if a == code else -4.0,
    } for a in ASCII)
    return {
        "schema": "natural400.fixed-text-coordinate.constant-head-plan.v1",
        "position": position, "code": code, "rows": rows,
        "planned_parameter_words": 94 * 17, "parameter_box": (-4.0, 4.0),
        "real_logit_margin": 8, "all_other_parameter_words_unchanged_required": True,
        "original_owner_binding_required": True,
        "owner_constructed": False, "head_executed": False,
        "minimum_weight_change_claimed": False,
        "actual_hard_outputs_and_full8_gate_still_required": True,
    }
