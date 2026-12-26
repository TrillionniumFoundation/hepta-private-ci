"""Paired comparisons and exact supporting intervals of linear byte prices."""
from fractions import Fraction
from ...factors.training import summarize


def summary(rows):
    out = {k: summarize([r[k] for r in rows]) for k in rows[0]}
    ratios = [r["bytes"]/r["new"] for r in rows]
    out["bytes_per_exclusion"] = dict(mean=sum(ratios)/len(rows), low=min(ratios), high=max(ratios))
    out["independent_fraction"] = out["independent"]["mean"]/82
    return out


def comparisons(runs):
    ours = runs["E1D"]
    out = {}
    for key in ("P1D", "P4D", "P41D"):
        other = runs[key]
        fields = ("teacher", "bytes", "payload", "headers", "idle", "waits", "duplicate")
        diff = {}
        for k in fields:
            pairs = [a[k]-b[k] for a, b in zip(ours, other)]
            diff[k] = dict(**summarize(pairs), fewer=sum(x < 0 for x in pairs),
                           equal=sum(x == 0 for x in pairs), more=sum(x > 0 for x in pairs))
        out[key] = diff
    return out


def prices(runs):
    # All policies have the same number of replay seeds. Integer totals keep ties exact.
    points = {key: tuple(sum(r[k] for r in rows) for k in ("teacher", "bytes"))
              for key, rows in runs.items() if all(
                  r["passed"] == 82 and r["requests"] == 733 and r["drift"] == 0 for r in rows)}
    eligible = {}
    for name, (h, b) in points.items():
        if any(g <= h and a <= b and (g, a) != (h, b) for g, a in points.values()):
            continue
        lo = max([Fraction(0)] + [Fraction(b-a, g-h) for g, a in points.values() if g > h])
        hi = min((Fraction(a-b, h-g) for g, a in points.values() if g < h), default=None)
        eligible[name] = (dict(minimum=str(lo), maximum=None if hi is None else str(hi))
                          if hi is None or lo <= hi else "unsupported")
    return eligible
