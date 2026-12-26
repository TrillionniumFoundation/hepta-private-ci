"""Check disjoint subtree replacements on complete, exact four-root synthetic tables."""

import argparse
import os
import random
from fractions import Fraction as Q
from pathlib import Path

from select_rule import save, sha

from policy_tree import AT, PATHS, Tree, lookup

FEE = Q(1, 16384)


def value(mass, pay, plan):
    roots = []
    for b, tree in enumerate(plan):
        action, bits = lookup(tree)
        total = Q(0)
        for z in range(4):
            q = pay[b][z][action[z]]
            total += mass[b][z] * (q - q * q - int(bits[z]) * FEE)
        roots.append(total / sum(mass[b]))
    j = sum(sum(p) * (h - h * h) for p, h in zip(mass, roots, strict=True))
    return roots, j


def check():
    rng = random.Random(461371)
    outcomes = []
    for _ in range(128):
        w = [rng.randint(1, 50) for _ in range(16)]
        m = [[Q(w[4 * b + z], sum(w)) for z in range(4)] for b in range(4)]
        pay = [
            [
                [
                    Q(rng.randint(1, 2399), 10000)
                    for _ in range(sum(len(AT[t]) for t in PATHS))
                ]
                for _ in range(4)
            ]
            for _ in range(4)
        ]
        options = [[] for _ in range(4)]
        for b in range(4):
            first = rng.choice((1, 2))
            after = 3 - first
            base = [Tree(int(rng.choice(AT[(first,)]))) for _ in range(2)]
            upper = [
                Tree(
                    after,
                    True,
                    tuple(Tree(int(rng.choice(AT[(first, after)]))) for _ in range(2)),
                )
                for _ in range(2)
            ]
            for mask in range(4):
                options[mask].append(
                    Tree(
                        first,
                        True,
                        tuple(
                            upper[i] if mask & (1 << i) else base[i] for i in range(2)
                        ),
                    )
                )
        (h, j), (u, r), (v, s), (a, t) = (value(m, pay, p) for p in options)
        gains = 0
        pair = 0
        for b in range(4):
            x = u[b] - h[b]
            y = v[b] - h[b]
            if a[b] != h[b] + x + y:
                raise ArithmeticError("inner values not additive")
            gains += sum(m[b]) * ((1 - 2 * h[b]) * (x + y) - (x + y) ** 2)
            pair -= 2 * sum(m[b]) * x * y
        if gains != t - j or t - j != (r - j) + (s - j) + pair:
            raise ArithmeticError("outer joint effect")
        outcomes.append(pair)
    return {
        "seed": 461371,
        "cases": len(outcomes),
        "roots": len(outcomes) * 4,
        "positive": sum(x > 0 for x in outcomes),
        "negative": sum(x < 0 for x in outcomes),
        "max_magnitude": float(max(abs(x) for x in outcomes)),
        "max_identity_error": "0",
        "code": sha(Path(__file__)),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    os.umask(0o077)
    result = check()
    print(result)
    save(p.parse_args().out, result)
