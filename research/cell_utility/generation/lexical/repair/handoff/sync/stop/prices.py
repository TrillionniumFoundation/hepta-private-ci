"""For a common order, compare actual bills with and without stopping."""
from ....factors.training import summarize
from ..prices import prices


def differences(left, right):
    result = {}
    for k in ("teacher", "bytes", "payload", "headers", "idle", "waits"):
        paired = [a[k]-b[k] for a, b in zip(left, right)]
        result[k] = dict(**summarize(paired), fewer=sum(i < 0 for i in paired),
                         equal=sum(i == 0 for i in paired), more=sum(i > 0 for i in paired))
    return result


def report(runs):
    eligible = {k: rows for k, rows in runs.items()
                if not k.startswith("old") and all(r["passed"] == 82 and r["requests"] == 733
                                                   and r["drift"] == 0 for r in rows)}
    points = {k: tuple(sum(r[s] for r in rows) for s in ("teacher", "bytes", "idle"))
              for k, rows in eligible.items()}
    three = [k for k, x in points.items() if not any(
        x != y and all(a >= b for a, b in zip(x, y)) for y in points.values())]
    pairs = {k[3:]+"_minus_"+k: differences(runs[k[3:]], rows)
             for k, rows in runs.items() if k.startswith("old")}
    for i, j in (("H1_2", "P1"), ("H2_4", "E2"), ("E1", "P1"), ("E2", "P4")):
        pairs[i+"_minus_"+j] = differences(runs[i], runs[j])
    return dict(two=prices(eligible), three=three, differences=pairs)
