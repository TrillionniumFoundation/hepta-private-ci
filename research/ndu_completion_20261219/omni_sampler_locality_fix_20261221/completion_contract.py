"""Pure Python completion classification; never generates or decodes tokens."""


class IncompleteCanvasError(ValueError):
    pass


def classify_completion(rows, prompt_length, mask_token_id):
    if type(prompt_length) is not int or prompt_length < 0:
        raise ValueError("Nonnegative integral prompt length required")
    if type(mask_token_id) is not int or not isinstance(rows, (list, tuple)) or not rows:
        raise ValueError("Integral mask id and nonempty batch required")
    widths = set()
    remaining = []
    for row in rows:
        if not isinstance(row, (list, tuple)) or any(type(token) is not int for token in row):
            raise ValueError("Each canvas row must contain integer token ids")
        if len(row) < prompt_length:
            raise ValueError("Prompt extends beyond the canvas")
        widths.add(len(row))
        remaining.append(sum(token == mask_token_id for token in row[prompt_length:]))
    if len(widths) != 1:
        raise ValueError("Rectangular batch required")
    return dict(status="COMPLETE" if not any(remaining) else "INCOMPLETE",
                remaining_masks_per_row=remaining, complete=not any(remaining),
                additional_generation_calls=0)


def require_complete(rows, prompt_length, mask_token_id):
    result = classify_completion(rows, prompt_length, mask_token_id)
    if not result["complete"]:
        raise IncompleteCanvasError("Canvas still has generated MASK positions; decoding is not authorized")
    return result
