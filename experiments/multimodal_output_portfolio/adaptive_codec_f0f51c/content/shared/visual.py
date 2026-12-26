"""Measured, separately authorized RGB revisions on an existing session."""

import numpy as np
from media import Outputs
from native import from_words


def blended_visual(visual, obs, heads, letter, sources, current):
    factors = visual.coefficients()
    if (
        type(factors) is not tuple
        or len(factors) != 2
        or any(type(k) is not int or not 0 <= k <= 8 for k in factors)
        or sources != (0, 2 * int(factors[0] > 0), 0, 2 * int(factors[1] > 0))
    ):
        raise ValueError("unfunded blend")
    if factors == (0, 0):
        return current
    original = from_words(obs[0], letter, heads[0])
    fields = []
    for k, name in zip(factors, ("image", "video"), strict=True):
        old, new = getattr(original, name), getattr(current, name)
        if k == 0:
            np.testing.assert_array_equal(old, new)
            fields.append(old)
            continue
        ref = (
            ((8 - k) * old.astype(np.int32) + k * new.astype(np.int32) + 4) // 8
        ).astype(np.uint8)
        mixed = visual.pixels(old.copy(), new.copy(), k)
        if mixed.shape != ref.shape or mixed.dtype != ref.dtype:
            raise ValueError("blend format")
        np.testing.assert_array_equal(mixed, ref)
        fields.append(mixed)
    return Outputs(
        current.script,
        current.audio,
        fields[1],
        fields[0],
        current.prob,
        current.design,
    )
