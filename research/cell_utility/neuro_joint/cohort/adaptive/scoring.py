"""Replay the same trajectories and report paired, source-balanced gains."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..samples import check
from ..support.fit import HERE as SUPPORT
from ..support.panels import cohorts
from .initial import HERE, LAMBDA, PREVIOUS, load
from .paths import ARMS, EPS, REGRETS, WEIGHTS, replay

DRAWS, SEED = 10000, 26122865
PANELS = ("test", "dev", "absent", "related")
CONTRASTS = {
    "simple_local": ("local", "simple"), "simple_global": ("global", "simple"),
    "simple_cool64": ("cool64", "simple"), "organized_simple": ("simple", "organized"),
    "organized_local": ("local", "organized"), "organized_global": ("global", "organized"),
    "centroid_simple": ("simple", "by_centroid"), "nearest_simple": ("simple", "by_nearest"),
    "selected_simple": ("simple", "by_selected"), "no_selection_simple": ("simple", "no_selection"),
    "shared": ("local", "global"), "cooling": ("global", "cool64"),
}
PRIMARY = tuple(CONTRASTS)[:4]


def as_map(keys, row):
    return dict(zip(keys, row.tolist(), strict=True))


def summarize(rows, roster, panel):
    ids = [j for j, row in enumerate(roster) if (
        row["panel"] == panel if panel in PANELS[:2] else row["related"] == (panel == "related"))]
    services = sorted({roster[j]["service"] for j in ids})
    n = len(services)
    counts = np.random.default_rng([SEED, PANELS.index(panel)]).multinomial(n, np.full(n, 1/n), DRAWS)
    def group(k):
        return np.stack([np.mean([rows[j][k] for j in ids if roster[j]["service"] == s], axis=0)
                         for s in services])
    loss, early, warm = (group(k) for k in ("brier", "first8", "first16"))
    metrics = {}
    for key, (control, target) in CONTRASTS.items():
        a, b = ARMS.index(control), ARMS.index(target)
        gain = loss[:, a]-loss[:, b]
        lower = np.quantile(counts @ gain/n, .05/12)
        metrics[key] = dict(gain=float(gain.mean()), by_source=gain.tolist(),
                            wins=int((gain > 0).sum()), worst=float(gain.min()), lower=float(lower),
                            first8=float((early[:, a]-early[:, b]).mean()),
                            first16=float((warm[:, a]-warm[:, b]).mean()))
    exposure = {k: as_map(WEIGHTS, group(k).mean(axis=0)) for k in ("first", "last", "average")}
    regret = dict(mean_terminal=as_map(REGRETS, group("terminal").mean(axis=0)),
                  worst_prefix=as_map(REGRETS, np.max([rows[j]["worst"] for j in ids], axis=0)),
                  min_slack=np.min([rows[j]["min_slack"] for j in ids], axis=0).tolist(),
                  max_rounding=max(rows[j]["max_rounding"] for j in ids))
    return dict(services=services, sources=n, receivers=len(ids), dialogues=sum(roster[j]["held"] for j in ids),
                brier=as_map(ARMS, loss.mean(axis=0)), comparisons=metrics, weights=exposure, regret=regret)


def score(repo, archive, work):
    folder = Path(work)
    folder.mkdir(exist_ok=True, parents=True)
    start = perf_counter()
    data, known = load(archive)
    check(known == json.loads((HERE/"initial.json").read_text()), "initial")
    targets, _, _, meta = cohorts(repo, scoring=True)
    check(meta == json.loads((SUPPORT/"training.json").read_text())["inputs"], "partition")
    old = json.loads((PREVIOUS/"results.json").read_text())["panels"]
    loaded = perf_counter()
    report, errors = {}, []
    roster = known["roster"]
    for j, penalty in enumerate(LAMBDA):
        rows = []
        for key, p in targets.items():
            for held in p.held:
                i = len(rows)
                check(roster[i]["panel"] == key and roster[i]["held"] == len(held), "endpoint")
                rows.append(replay([p.data[m] for m in held], data["beta"][j, i],
                                   data["gram"][i], data["alpha"][i], penalty))
        check(len(rows) == len(roster), "coverage")
        report[str(penalty)] = {k: summarize(rows, roster, k) for k in PANELS}
        for key, view in report[str(penalty)].items():
            prev = old[key]["stages"]["online"]["brier"][str(penalty)]
            errors += [abs(view["brier"][k]-prev[k]) for k in ARMS[:5]]
    check(max(errors) < EPS, "raw route losses")
    gates = {}
    for key in PANELS[:3]:
        panel = report["0.5"][key]
        gates[key] = {}
        for name in PRIMARY:
            x = panel["comparisons"][name]
            gates[key][name] = x["gain"] >= .001 and x["wins"] > panel["sources"]/2 and x["lower"] > 0
    timing = dict(prepare_s=loaded-start, score_s=perf_counter()-loaded)
    (folder/"timing.json").write_text(json.dumps(timing, sort_keys=True, indent=1)+"\n")
    return dict(program=known["program"], draws=DRAWS, gates=gates, old_error=max(errors), panels=report)


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
