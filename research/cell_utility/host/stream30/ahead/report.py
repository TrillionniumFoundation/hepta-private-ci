"""Shadow work, lead and full-price summaries on matched repetitions."""
from collections import Counter
from stream_owner import require
from ..dispatch.compare import stats, matches
from ..timing.metrics import SCRIPTS


PATHS = "NDJPU"
LAGS = (0, 40, 250, 1000)


def grid(n, lags):
    for k in range(n):
        for i in range(len(lags)):
            wait = lags[(i+k) % len(lags)]
            for j in range(2):
                for p in range(5):
                    yield k, SCRIPTS[(j+k+i) % 2], wait, PATHS[(p+k) % 5]


def edges(rows, paired, positions):
    line = [(a["stamps"][i], b["stamps"][i]) for a, b in zip(rows, paired, strict=True)
            for i in positions]
    out = dict(total=len(line))
    got = [(x, y) for x, y in line if x["hint"] is not None]
    out.update(missing=len(line)-len(got), right=sum(x["right"] for x, _ in got))
    for kind in ("dispatch", "output"):
        out[kind] = [sum(x["hint"] < min(x[kind], y[kind]) and x["right"] == hit
                          for x, y in got) for hit in (True, False)]
    if got:
        out["lead"] = stats([min(x["output"], y["output"])-x["hint"] for x, y in got])
    if line[0][0]["verified"] is not None:
        out["lag"] = stats([x["verified"]-x["arrived"] for x, _ in line])
    return out


def summarize(rows, n, lags):
    require(len(rows) == len(lags)*len(PATHS)*2*n, "missing cell")
    result = {}
    for script in SCRIPTS:
        for wait in lags:
            subset = result[f"{script}_{wait}"] = {}
            grouped = {m: [rows[k, script, wait, m] for k in range(n)] for m in PATHS}
            for mode, sample in grouped.items():
                group = subset[mode] = {key: stats([s[key] for s in sample])
                                        for key in ("wall", "cpu", "drain", "sleep")}
                work = Counter()
                for s in sample:
                    work.update(s["work"])
                group.update(initial=edges(sample, grouped["N"], [0]),
                             follow=edges(sample, grouped["N"], [1, 2]), work=dict(work),
                             versus_N=matches(sample, grouped["N"]))
                if mode in "JPU":
                    group["versus_D"] = matches(sample, grouped["D"])
    return result
