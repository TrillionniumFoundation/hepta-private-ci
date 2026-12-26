"""NEW source-only image work block, using the original RGB8 mask/serializer ABI.

No model, target, bank or codec call. The actual source/fee/codec closure must be
frozen before use. Callers retain complete requests and returned workspaces.
"""
LENGTH = 3072


def _image(values, label):
    if type(values) is not tuple or len(values) != LENGTH:
        raise ValueError(label + ": full RGB8 tuple required")
    if any(type(v) is not int or not 0 <= v <= 255 for v in values):
        raise ValueError(label + ": integer RGB8 domain")


def complete_horizontal_repair(observed_values, current_values, *, retain):
    """One complete 768-sample block from input-visible x=7/x=24 boundaries.

    current_values is the prior actual generated image. Its returned replacement
    workspace must be consumed by the original integer serializer, not overwritten
    by another head forward. All other modalities are left outside this function.
    """
    _image(observed_values, "observed")
    _image(current_values, "current")
    if not callable(retain):
        raise ValueError("retainer required")
    missing = tuple(96*y + 3*x + c
                    for y in range(8, 24) for x in range(8, 24) for c in range(3))
    hidden = frozenset(missing)
    if any(observed_values[k] != 128 for k in missing):
        raise ValueError("original fixed-mask filler differs")
    if any(current_values[k] != observed_values[k]
           for k in range(LENGTH) if k not in hidden):
        raise ValueError("visible image changed before work")
    out = list(current_values)
    for y in range(8, 24):
        for x in range(8, 24):
            for c in range(3):
                left = observed_values[96*y + 3*7 + c]
                right = observed_values[96*y + 3*24 + c]
                out[96*y + 3*x + c] = ((24-x)*left + (x-7)*right + 8) // 17
    result = {
        "values": tuple(out), "completed_blocks": 1,
        "integer_output_assignments": 768,
        "declared_interpolation_arithmetic": 7 * 768,
        "arithmetic_scope": "two subtracts, two multiplies, two adds and floordiv per output; indexing/validation/copy/I/O are separate",
        "target_accesses": 0, "hepta_calls": 0,
        "state_consumed": "actual image workspace and input-visible boundaries",
        "state_returned": "workspace consumed by next hard integer serialization",
        "status": "complete_block_return_not_adoption",
    }
    retain({"name": "image_horizontal_block_return", "value": result})
    if any(result["values"][k] != observed_values[k]
           for k in range(LENGTH) if k not in hidden):
        raise ValueError("visible preservation failed")
    return result
