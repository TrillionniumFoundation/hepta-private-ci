"""Paired clocks on one process. Keep only count and duration aggregates."""
from itertools import product
from statistics import median
from stream_owner import require


MODES = "NEBR"
PACINGS = "PKGL"
SCRIPTS = ("same", "changed")
KEYS = tuple(product(PACINGS, MODES))
NS = 1_000_000
BUDGET = 10*NS


def schedule(n):
    """Cycle each delivery path through all four positions; alternate the two scripts."""
    for k in range(n):
        for step in range(4):
            pace = PACINGS[(k+step) % 4]
            for b in range(2):
                script = SCRIPTS[(k+b) % 2]
                for i in range(4):
                    yield k, script, pace, MODES[(k+i) % 4]


def summary(values):
    require(values, "empty measurement panel")
    return [sum(values)/len(values), median(values)]


def pair(a, b):
    require(len(a) == len(b) and a, "unpaired")
    return {name: summary([x[name]-y[name] for x, y in zip(a, b, strict=True)])
            for name in ("wall", "cpu")}


def lead(seq, positions):
    # Each entry is (clocks, actual host return time or None, correct flag).
    panel = [row["actions"][i] for row in seq for i in positions]
    got = sum(t is not None for _, t, _ in panel)
    good = sum(c for _, _, c in panel)
    result = dict(total=len(panel), missing=len(panel)-got, correct=good, wrong=got-good)
    for key in ("hook", "dispatch", "compute", "output", "function"):
        possible = [(t, c, times[key]) for times, t, c in panel if key in times]
        if not possible:
            continue
        margins = [(stamp-t, c) for t, c, stamp in possible if t is not None]
        right = sum(gap > 0 and c for gap, c in margins)
        wrong = sum(gap > 0 and not c for gap, c in margins)
        result[key] = [len(possible), right, wrong, len(possible)-len(margins),
                       len(margins)-right-wrong]
        if key == "dispatch":
            result["ahead_ms"] = sum(c and gap >= NS for gap, c in margins)
            if margins:
                result["lead_ns"] = summary([gap for gap, _ in margins])
    return result


def summarize(rows, n):
    require(len(rows) == n*len(KEYS)*len(SCRIPTS), "missing trial")
    out = {}
    for script in SCRIPTS:
        table = out[script] = {}
        groups = {(p, m): [rows[k, script, p, m] for k in range(n)] for p, m in KEYS}
        for (p, m), seq in groups.items():
            result = table[p+m] = dict(
                wall=summary([r["wall"] for r in seq]), cpu=summary([r["cpu"] for r in seq]),
                versus_N=pair(seq, groups[p, "N"]),
                initial=lead(seq, [0]), follow=lead(seq, [1, 2]),
                packets=sum(r["packets"] for r in seq))
            if p in "GL":
                result["versus_control"] = pair(seq, groups[("K" if p == "G" else "P"), m])
                durations = [v for row in seq for v in row["waits"]]
                require(len(durations) == 2*n, "unexpected delays")
                result["wait"] = summary(durations)
                if p == "G":
                    result["timeout"] = sum(row["timeouts"] for row in seq)
                    result["over_budget"] = sum(v > BUDGET for v in durations)
    return out
