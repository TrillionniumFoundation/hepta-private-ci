"""One dispatch against two measured deadlines with matched clocks and equal sample size."""
from statistics import median
from stream_owner import require
from ..timing.metrics import NS, SCRIPTS

METHODS = "NSATMC"


def order(n):
    for i in range(n):
        for s in range(2):
            for pos in range(len(METHODS)):
                yield i, SCRIPTS[(i+s) % 2], METHODS[(i+pos) % len(METHODS)]


def stats(values):
    return [sum(values)/len(values), median(values)]


def score(rows, paired, positions):
    attempts = [(row["positions"][i], ref["positions"][i][0])
                for row, ref in zip(rows, paired, strict=True) for i in positions]
    got = [(d-h, end-h, c) for (d, h, c), end in attempts if h is not None]
    result = dict(total=len(attempts), missing=len(attempts)-len(got),
                  correct=sum(c for _, _, c in got), wrong=sum(not c for _, _, c in got),
                  only_self=sum(c and own > 0 >= ref for own, ref, c in got),
                  both_ms=sum(c and min(own, ref) >= NS for own, ref, c in got))
    for key, edge in (("actual", lambda a, b: a), ("paired", lambda a, b: b), ("both", min)):
        result[key] = [sum(edge(a, b) > 0 and c == hit for a, b, c in got)
                       for hit in (True, False)]
    if got:
        result["lead"] = stats([a for a, _, _ in got])
        result["lead_vs_N"] = stats([b for _, b, _ in got])
    result["dispatch_shift"] = stats([d-end for (d, _, _), end in attempts])
    return result


def matches(rows, base):
    return {key: stats([r[key]-b[key] for r, b in zip(rows, base, strict=True)])
            for key in ("drain", "wall", "cpu")}


def summarize(data, n):
    require(len(data) == n*len(SCRIPTS)*len(METHODS), "missing observations")
    panel = {}
    for s in SCRIPTS:
        groups = {m: [data[i, s, m] for i in range(n)] for m in METHODS}
        out = panel[s] = {}
        for m, rows in groups.items():
            base = groups["N"]
            obj = out[m] = dict(initial=score(rows, base, [0]), follow=score(rows, base, [1, 2]),
                                extra=matches(rows, base))
            for key in ("drain", "wall", "cpu"):
                obj[key] = stats([r[key] for r in rows])
            obj["tail"] = stats([r["wall"]-r["drain"] for r in rows])
            if m in "TMC":
                obj["difference"] = matches(rows, groups[{"T": "A", "M": "T", "C": "S"}[m]])
    return panel
