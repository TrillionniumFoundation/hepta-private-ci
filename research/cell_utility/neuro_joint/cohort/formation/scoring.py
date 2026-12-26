"""Replay only the post-feedback suffix; keep source and direction contrasts paired."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..samples import check
from ..support.fit import stamp
from .core import ARMS, DIRECT, EPS, POOLS, SEED, design, score_source
from .fit import HERE, program
from .panels import evaluate

GROUPS = ("test", "dev", "absent", "related")
PRIMARY = ("random", "permuted", "pooled", "cool_full")
DRAWS = 10000


def contrast(gain, counts):
    n = len(gain)
    lower = np.quantile(counts @ gain/n, .05/12)
    return dict(mean=float(gain.mean()), wins=int((gain > 0).sum()), worst=float(gain.min()),
                by_source=gain.tolist(), lower=float(lower),
                passed=bool(gain.mean() >= .001 and (gain > 0).sum() > n/2 and lower > 0.))


def panel_summary(rows, roster, group, online, prefix):
    keep = [j for j, row in enumerate(roster) if (
        row["panel"] == group if group in GROUPS[:2] else row["related"] == (group == "related"))]
    labels = sorted({roster[j]["service"] for j in keep})
    def grouped(table):
        return np.stack([np.mean([table[i] for i in keep if roster[i]["service"] == k], axis=0)
                         for k in labels])
    n = len(labels)
    counts = np.random.default_rng([SEED, GROUPS.index(group)]).multinomial(n, np.full(n, 1/n), DRAWS)
    names = DIRECT if online else ARMS
    report, previous = {}, None
    for size in POOLS:
        full = grouped([r[size][0] for r in rows])
        early = grouped([r[size][1] for r in rows]).mean(axis=1)
        scores = full.mean(axis=1)
        metrics = {}
        for j, key in enumerate(names[1:], 1):
            x = contrast(scores[:, j]-scores[:, 0], counts)
            x["first8"] = float((early[:, j]-early[:, 0]).mean())
            x["forward"] = float((full[:, ::2, j]-full[:, ::2, 0]).mean())
            x["reverse"] = float((full[:, 1::2, j]-full[:, 1::2, 0]).mean())
            metrics[key] = x
        summary = dict(brier=dict(zip(names, scores.mean(axis=0).tolist(), strict=True)), contrasts=metrics,
                       prefix_gain=float(grouped(prefix[str(size)]["prefix_gain_by_endpoint"]).mean()))
        if previous is not None:
            summary["change"] = dict(pair=contrast(previous[:, 0]-scores[:, 0], counts))
            for k in ("random", "permuted", "cool_full"):
                j = names.index(k)
                increment = (scores[:, j]-scores[:, 0])-(previous[:, j]-previous[:, 0])
                summary["change"][k] = contrast(increment, counts)
        previous = scores
        report[str(size)] = summary
    return dict(sources=n, services=labels, receivers=len(keep),
                held=sum(roster[i]["held"]-8 for i in keep), pools=report)


def replay(material, sequence, roster, online):
    results = []
    elapsed = {str(k): 0. for k in POOLS}
    for i, rows in enumerate(sequence):
        ds = design(material["gram"][i], material["rhs"][i], rows, online)
        group = [j for j, row in enumerate(roster) if row["panel"] == roster[i]["panel"]]
        own = group.index(i)
        scores = {}
        for n in POOLS:
            start = perf_counter()
            pair = material[f"pair{n}"][:, group]
            naive = material[f"top{n}"][:, group]
            scores[n] = score_source(ds, material[f"cand{n}"], material[f"all{n}"],
                                     material[f"pool{n}"][:, i], pair, naive, own, online)
            elapsed[str(n)] += perf_counter()-start
        base = [x[0][:, DIRECT.index("local")] for x in scores.values()]
        check(np.ptp(np.stack(base)) < EPS, "local path")
        results.append(scores)
    return results, elapsed


def score(repo, work):
    start = perf_counter()
    folder = Path(work)
    frozen = json.loads((HERE/"training.json").read_text())
    check(program() == frozen["program"], "program")
    with np.load(folder/"frozen.npz", allow_pickle=False) as f:
        arrays = {k: f[k] for k in f.files}
    check(stamp(arrays) == frozen["archive"], "edges and heads")
    sequence = evaluate(repo, frozen["inputs"])
    check(sum(map(len, sequence)) == frozen["inputs"]["held"], "score coverage")
    roster = frozen["inputs"]["roster"]
    ready = perf_counter()
    reports, clocks = {}, {}
    for mode in ("frozen", "online"):
        online = mode == "online"
        results, clocks[mode] = replay(arrays, sequence, roster, online)
        reports[mode] = {k: panel_summary(results, roster, k, online, frozen["diagnostics"]) for k in GROUPS}
    gates = {k: {j: reports["frozen"][k]["pools"]["52"]["contrasts"][j]["passed"]
                 for j in PRIMARY} for k in GROUPS[:3]}
    timing = dict(load_s=ready-start, score_s=perf_counter()-ready, projection_s=clocks,
                  prepare=json.loads((folder/"prepare.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(timing, sort_keys=True, indent=1)+"\n")
    return dict(archive=frozen["archive"], draws=DRAWS, report=reports, gates=gates,
                steps=sum(len(y) for rows in sequence for _, y in rows))


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
