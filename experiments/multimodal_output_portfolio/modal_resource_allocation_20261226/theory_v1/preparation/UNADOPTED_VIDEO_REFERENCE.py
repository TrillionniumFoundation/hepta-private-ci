# NOT ACTIVE: superseded before execution by reuse of repo_audit video_residual.py.
"""One source-only video-work block; no model, target, codec or solver calls.

The exact integer repair consumes only visible endpoint RGB8 samples. The caller
must retain the whole request before entry, then retain this complete return
before any independent hard serialization/quality/acceptance step. All other
modalities remain outside this function and must be preserved byte for byte.
"""
FRAME = 3072
LENGTH = 4 * FRAME
FIRST_MISSING = FRAME
END_MISSING = 3 * FRAME


def _pixels(values, label):
    if type(values) is not tuple or len(values) != LENGTH:
        raise ValueError(label + ": complete four-frame RGB8 tuple required")
    if any(type(v) is not int or not 0 <= v <= 255 for v in values):
        raise ValueError(label + ": integer RGB8 domain")


def complete_endpoint_repair(observed_values, current_values, *, retain):
    """Replace exactly the 6144 missing samples of the two middle frames.

    This is one *complete* block, never billed as a fractional block just because
    its returned bytes were later blended. No Hepta state is accessed or changed.
    """
    _pixels(observed_values, "observed")
    _pixels(current_values, "current workspace")
    if not callable(retain):
        raise ValueError("complete-return retainer required")
    if any(observed_values[k] != 128
           for k in range(FIRST_MISSING, END_MISSING)):
        raise ValueError("fixed original missing-mask/filler contract")
    visible = tuple(range(FRAME)) + tuple(range(3 * FRAME, LENGTH))
    if any(current_values[k] != observed_values[k] for k in visible):
        raise ValueError("visible sample changed before work")
    out = list(current_values)
    for k in range(FRAME):
        left = observed_values[k]
        right = observed_values[3 * FRAME + k]
        out[FRAME + k] = (2 * left + right + 1) // 3
        out[2 * FRAME + k] = (left + 2 * right + 1) // 3
    result = {
        "values": tuple(out),
        "state_consumed": "current_video_workspace_and_visible_endpoint_frames",
        "state_returned": "new_video_workspace_for_next_hard_serialization",
        "completed_blocks": 1,
        "integer_output_assignments": 2 * FRAME,
        "declared_core_integer_arithmetic": 8 * FRAME,
        "arithmetic_scope": "multiply/add/floordiv in the two interpolation expressions only",
        "missing_offset_start": FIRST_MISSING,
        "missing_offset_stop": END_MISSING,
        "target_accesses": 0,
        "hepta_calls": 0,
        "status": "complete_block_return_not_adoption",
    }
    retain({"name": "video_endpoint_block_return", "value": result})
    if any(result["values"][k] != observed_values[k] for k in visible):
        raise ValueError("visible preservation failed")
    return result
