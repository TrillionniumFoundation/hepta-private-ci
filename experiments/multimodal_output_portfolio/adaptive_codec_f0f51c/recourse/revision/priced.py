"""Exact empirical margin sweep for a charged pre-buy threshold and optional reuse bit."""

from dataclasses import dataclass

import numpy as np
from blend_rule import sample_weights
from outcome import utility
from policy_tree import PRICE
from recursive_value import TAU

TOL = 1e-12
FIXED = ("all", "reuse", "public", "public-reuse", "billing")
FIT = ("before", "both", "choose")


@dataclass(frozen=True)
class Signals:
    eligible: np.ndarray
    gap: np.ndarray
    same: np.ndarray

    def __post_init__(self):
        if (
            self.gap.ndim != 1
            or self.eligible.shape != self.gap.shape
            or self.same.shape != self.gap.shape
            or self.same.dtype != np.bool_
            or self.eligible.dtype != np.bool_
            or not np.isfinite(self.gap).all()
            or (self.gap < 0).any()
            or not self.same[~self.eligible].all()
        ):
            raise ValueError("malformed signals")


def prior(start, allowed):
    if (
        start.shape != (len(allowed), 9)
        or allowed.shape != start.shape
        or allowed.dtype != np.bool_
        or not allowed.any(1).all()
        or not np.isfinite(start).all()
    ):
        raise ValueError("no legal prediction")
    scores = np.where(allowed, start, -np.inf)
    more = allowed.sum(1) > 1
    gap = np.zeros(len(more))
    gap[more] = np.diff(np.sort(scores[more], axis=1)[:, -2:], axis=1)[:, 0]
    return more, gap, scores.argmax(1)


def signals(logits, allowed):
    more, gap, first = prior(logits[:, 0], allowed)
    _, _, second = prior(logits[:, 1], allowed)
    return Signals(more, gap, first == second)


def choose(rule, eligible, gap):
    if rule["mode"] == "all":
        return True, 0
    if rule["mode"] == "none" or not eligible:
        return False, 0
    if rule["mode"] == "public":
        return True, 0
    if rule["mode"] != "threshold" or not np.isfinite(rule["limit"]):
        raise ValueError("wrong threshold")
    return bool(gap < rule["limit"]), 1


def acquire(rule, eligible, gap, read_same):
    """Read a post-purchase bit exactly when a paid equality test was requested."""
    buy, n = choose(rule, eligible, gap)
    if not buy:
        return 0, n
    if not rule["read"]:
        return 5, n
    v = read_same()
    if type(v) is not bool:
        raise ValueError("bad comparison")
    return (1 if v else 5), n + 1


def route(b, signal, rules):
    ans = np.array(
        [
            acquire(
                rules[j],
                signal.eligible[i],
                signal.gap[i],
                lambda row=i: bool(signal.same[row]),
            )
            for i, j in enumerate(b)
        ]
    ).T
    if (ans[1] > 2).any():
        raise ArithmeticError("excess readings")
    return ans


def fixed(b, signal, name):
    if name not in FIXED:
        raise ValueError("unknown fixed policy")
    if name == "billing":
        return np.vstack((np.where(signal.same, 1, 5), np.zeros(len(b), dtype=int)))
    rule = {
        "mode": "public" if name.startswith("public") else "all",
        "read": "reuse" in name,
    }
    return route(b, signal, [rule] * 4)


def conditional(law, root, p):
    sel = law.b == root
    w = p[sel] / p[sel].sum()
    kernel = w[:, None] * ((law.z[sel, None] == np.arange(4)) + TAU / 4) / (1 + TAU)
    return sel, w, kernel


def sweep(law, u, signal, b, read):
    sel, w, weights = conditional(law, b, sample_weights(law.actor))
    pz = weights.sum(0)
    use = np.flatnonzero(signal.eligible[sel])
    margin = signal.gap[sel]
    idx = use[np.argsort(margin[use], kind="stable")]
    n = len(idx)
    stop = u[sel, 0]
    source = np.where(signal.same[sel] & read, 1, 5)
    change = u[sel][np.arange(len(w)), source] - stop
    increments = weights[idx] * change[idx, None]
    totals = (weights.T @ stop)[None] + np.vstack((np.zeros(4), increments.cumsum(0)))
    gross = (totals - totals**2 / pz).sum(1)
    bought = np.r_[0.0, np.cumsum(w[idx])]
    openings = np.flatnonzero(np.diff(margin[idx]) > 0) + 1
    out = []
    for j in (0, *openings, *([n] if n else [])):
        mode = "none" if not j else "public" if j == n else "threshold"
        limit = None
        if mode == "threshold":
            left, right = margin[idx[j - 1]], margin[idx[j]]
            mid = left + (right - left) * 0.5
            limit = float(mid if mid > left else right)
        bits = float(
            (bought[-1] if mode == "threshold" else 0.0) + int(read) * bought[j]
        )
        out.append(
            {
                "mode": mode,
                "limit": limit,
                "read": bool(read and j > 0),
                "H": float(gross[j] - PRICE * bits),
                "bits": bits,
                "buy": float(bought[j]),
            }
        )
    return out


def best(candidates):
    hi = max(t["H"] for t in candidates)
    return min(
        (r for r in candidates if r["H"] >= hi - TOL),
        key=lambda t: (t["bits"], t["buy"], t["limit"] or 0.0, t["read"]),
    )


def check(law, u, signal, rules):
    j, bits = route(law.b, signal, rules)
    chosen = u[np.arange(len(j)), j]
    p = sample_weights(law.actor)
    for b, rule in enumerate(rules):
        sel, w, weights = conditional(law, b, p)
        q = chosen[sel] @ weights / weights.sum(0)
        h = weights.sum(0) @ (q - q * q) - PRICE * (w @ bits[sel])
        np.testing.assert_allclose(
            [h, w @ bits[sel], w @ (j[sel] != 0)],
            [rule[k] for k in ("H", "bits", "buy")],
            rtol=0,
            atol=5e-14,
        )


def fit(law, grades, signal):
    if not np.array_equal(grades[signal.same, 0, 0], grades[signal.same, 1, 0]):
        raise ValueError("equal bytes scored differently")
    u = utility(grades)
    result = {name: [] for name in FIT}
    for b in range(4):
        a = sweep(law, u, signal, b, False)
        c = sweep(law, u, signal, b, True)
        for label, v in zip(FIT, (a, c, a + c), strict=True):
            result[label].append(best(v))
    for rules in result.values():
        check(law, u, signal, rules)
    return result
