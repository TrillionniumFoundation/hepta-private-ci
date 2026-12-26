"""Actor-paired tests of pooled exponential moments at risk coefficient four."""

import bisect
import math
from fractions import Fraction

import numpy as np

METHODS = ("initial", "fixed_iv", "validation_static", "commit", "feedback")
PAIRS = (
    ("fixed_iv", "initial"),
    ("feedback", "validation_static"),
    ("feedback", "commit"),
)
REPEATS = 65536
SEED = 791331


def cluster(x, speakers):
    if x.shape[0] != len(speakers) or not len(speakers) or not np.isfinite(x).all():
        raise ValueError("invalid panel")
    return np.stack([x[speakers == a].mean(axis=0) for a in np.unique(speakers)])


def exact_changes(table, speakers, k, j):
    """Compute baseline minus candidate exactly on the stored binary64 moments."""
    out = []
    for a in np.unique(speakers):
        x = table[speakers == a]
        y = sum(
            (
                Fraction.from_float(float(b)) - Fraction.from_float(float(c))
                for b, c in x[:, [j, k]]
            ),
            Fraction(0),
        )
        out.append(y / len(x))
    denominator = math.lcm(*(d.denominator for d in out))
    return [d.numerator * (denominator // d.denominator) for d in out]


def sign_sums(changes):
    sums = [0]
    for item in changes:
        sums = [s + v for s in sums for v in (-item, item)]
    return sums


def sign_test(changes):
    if not 0 < len(changes) <= 32 or not all(isinstance(v, int) for v in changes):
        raise ValueError("invalid sign enumeration")
    threshold = sum(changes)
    mid = len(changes) // 2
    left = sign_sums(changes[:mid])
    right = sorted(sign_sums(changes[mid:]))
    count = sum(len(right) - bisect.bisect_left(right, threshold - x) for x in left)
    return count, 1 << len(changes)


def holm(p):
    if not p or any(not 0 <= v <= 1 for v in p):
        raise ValueError("invalid p")
    out = [0.0] * len(p)
    maximum = 0.0
    for i, j in enumerate(sorted(range(len(p)), key=p.__getitem__)):
        maximum = min(1.0, max(maximum, p[j] * (len(p) - i)))
        out[j] = maximum
    return out


def ce(matrix):
    return -np.log(matrix.mean(0)) / 4


def assess(table, speakers):
    if table.shape != (len(speakers), len(METHODS)) or (table <= 0).any():
        raise ValueError("invalid moments")
    means = cluster(table, speakers)
    n = len(means)
    if n > 28:
        raise ValueError("unexpected speaker count")
    values = ce(means)
    rng = np.random.default_rng(SEED)
    sample = rng.integers(0, n, size=(REPEATS, n))
    draws = np.vstack(
        [ce(means[batch].transpose(1, 0, 2)) for batch in np.array_split(sample, 16)]
    )
    check = []
    for new, old in PAIRS:
        i, j = METHODS.index(new), METHODS.index(old)
        d = exact_changes(table, speakers, i, j)
        b, total = sign_test(d)
        lo, hi = np.quantile(draws[:, i] - draws[:, j], [0.025, 0.975])
        check.append(
            {
                "candidate": new,
                "base": old,
                "gain": float(values[i] - values[j]),
                "low": float(lo),
                "high": float(hi),
                "better": sum(v > 0 for v in d),
                "tie": sum(v == 0 for v in d),
                "worse": sum(v < 0 for v in d),
                "extreme": b,
                "assignments": total,
                "p": b / total,
            }
        )
    for record, corrected in zip(check, holm([r["p"] for r in check]), strict=True):
        record["holm"] = corrected
        record["passes"] = (
            record["gain"] > 0 and record["low"] > 0 and corrected <= 0.05
        )
    return {
        "speakers": n,
        "ce": dict(zip(METHODS, values.tolist(), strict=True)),
        "paired": check,
        "feedback_both": all(r["passes"] for r in check[1:]),
    }
