"""Exact rounding radii on the finite tables of terminal boundary observations."""

from fractions import Fraction as F
import itertools
import json
from pathlib import Path

import numpy as np
from scipy.linalg import hadamard


def radius(word, obs, H, C, m):
    x = [F(float(v)) for v in obs]
    avg = sum(x) / 16
    y = [v - avg for v in x]
    scores = []
    radii = []
    for j, bit in enumerate(word):
        vals = [-int(bit * H[i, j]) * v for i, v in enumerate(y)]
        q = [max(-m, min(m, round(v * m / C))) for v in vals]
        total = sum(q)
        if total <= 0:
            raise ArithmeticError("wrong initial decision")
        events = sorted(
            v - C * F(2 * k - 1, 2 * m)
            for v, l in zip(vals, q, strict=True)
            for k in range(-m + 1, l + 1)
        )
        scores.append(total)
        radii.append(events[total - 1])
    return min(scores), min(radii)


def run():
    cap = F(float(json.loads(Path("decode.json").read_text())["cap"]))
    H = hadamard(16)[:, 1:9]
    words = np.array(list(itertools.product([-1, 1], repeat=8)))
    idx = (words[:, None, :] * H[None, :, :] > 0) @ (2 ** np.arange(7, -1, -1))
    results = []
    for key in ["messages", "messages_new"]:
        y = np.array(json.loads(Path(key + ".json").read_text())["outputs"])
        for m in (3, 7):
            values = [radius(w, y[ix], H, cap, m) for w, ix in zip(words, idx, strict=True)]
            d = min(a[1] for a in values)
            assert d > 0
            results.append(
                dict(
                    panel=key,
                    bits=(m + 1).bit_length(),
                    smallest_score=min(v[0] for v in values),
                    centered_exact=str(d),
                    centered=float(d),
                    input_exact=str(d * F(8, 15)),
                    input=float(d * F(8, 15)),
                )
            )
    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
