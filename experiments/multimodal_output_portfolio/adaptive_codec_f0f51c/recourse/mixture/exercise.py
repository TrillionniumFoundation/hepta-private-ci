"""Independently check determinism, marginal prices, and mixture support from synthetic tables."""

import argparse
import os
from fractions import Fraction as F
from pathlib import Path

import numpy as np
from outcome import utility
from policy_tree import MENU, READS, lookup
from select_rule import save, sha

from exact import Market, dot, optimize

HERE = Path(__file__).resolve().parent


def benchmark(level):
    scores = np.full((4, 5, 4), level, dtype=float)
    scores[:, :, 0] = 0
    scores[[0, 3], 1, 0] = 1
    scores[[1, 2], 2, 0] = 1
    m = Market([1] * 4, utility(scores))
    start, end, g = optimize(m)
    if start.n or end.n or len(end.weight) != 2:
        raise ArithmeticError("unexpected support")
    used = [lookup(v.tree)[0].tolist() for v in end.support]
    if used != [[5] * 4, [20] * 4]:
        raise ArithmeticError("unexpected root choices")
    public = sum(
        w * m.mix((t,), (F(1),)).h for w, t in zip(end.weight, end.support, strict=True)
    )
    spread = sum(
        w * dot(m.p, ((x - y) ** 2 for x, y in zip(t.q, end.q, strict=True)))
        for t, w in zip(end.support, end.weight, strict=True)
    )
    if end.h - public != spread or start.h < public:
        raise ArithmeticError("wrong variance wedge")
    return {
        "common": level,
        "audio_weight": float(end.weight[0]),
        "base_H": float(start.h),
        "mixed_H": float(end.h),
        "public_H": float(public),
        "variance": float(spread),
        "J_gain": float((end.h - start.h) * (1 - end.h - start.h)),
        "last_gap": str(g[-1]),
    }


def run():
    result = [benchmark(i / 20) for i in range(1, 21)]
    rng = np.random.default_rng(32581)
    sampler = {mode: {"strict": 0, "width": [0] * 5, "max_calls": 0} for mode in READS}
    for k in range(128):
        p = rng.integers(0, 7, 4)
        if not p.any():
            p[0] = 1
        scores = rng.integers(-16, 65, (4, len(MENU))) / 256
        previous = None
        for mode in READS:
            m = Market(p, scores, mode)
            a, b, g = optimize(m)
            if mode == "commit":
                # Evaluate all 99 ex ante paths without DP, gains, trees or charges.
                offers = list(zip(*m.q, strict=True))
                best = max(dot(m.p, (x * (1 - x) for x in u)) for u in offers)
                if best != a.h:
                    raise ArithmeticError("deterministic commitment")
                slope = [w * (1 - 2 * t) for w, t in zip(m.p, b.q, strict=True)]
                if max(dot(slope, u) for u in offers) != dot(slope, b.q):
                    raise ArithmeticError("commit KKT")
            if (
                g[-1] != 0
                or a.h > b.h
                or len(b.weight) > 1 + np.count_nonzero(p)
                or b.h > a.h + g[0]
            ):
                raise ArithmeticError("incorrect optimum")
            if mode == "commit":
                previous = b.h
            if mode == "flex" and previous > b.h:
                raise ArithmeticError("nesting")
            r = sampler[mode]
            r["strict"] += int(b.h > a.h)
            r["width"][len(b.support) - 1] += 1
            r["max_calls"] = max(r["max_calls"], len(g))
    return {
        "code": {
            k: sha(HERE / k)
            for k in ("exercise.py", "exact.py", "../policy_tree.py", "../outcome.py")
        },
        "examples": result,
        "random": sampler,
        "panels_per_class": 128,
        "seed": 32581,
    }


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("out", type=Path)
    opt = arg.parse_args()
    os.umask(0o077)
    save(opt.out, run())
