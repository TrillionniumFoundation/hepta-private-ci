"""Aggregate every endpoint before source resampling. No tuning on the replay."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..samples import check
from ..support.fit import stamp
from ..support.panels import cohorts
from .initial import HERE, PREVIOUS, archive, program
from .paths import ARMS, EPS, replay

DRAWS, SEED = 10000, 26122844
PRIMARY = ("no_group", "constant")
GROUPS = ("test", "dev", "absent", "related")


def summarize(roster, rows, group):
    keep = [i for i, m in enumerate(roster)
            if (m["panel"] == group if group in GROUPS[:2] else m["related"] == (group == "related"))]
    labels = [roster[i]["service"] for i in keep]
    sources = sorted(set(labels))
    n = len(sources)
    def collapse(data):
        return np.array([np.mean([data[j] for j in range(len(keep)) if labels[j] == s], axis=0)
                         for s in sources])
    def by_service(key):
        return collapse([rows[i][key] for i in keep])
    def mean(f):
        return float(collapse([f(rows[i]) for i in keep]).mean())
    loss, hit, early, warm = (by_service(k) for k in ("brier", "hit", "first8", "first16"))
    counts = np.random.default_rng([SEED, GROUPS.index(group)]).multinomial(n, np.full(n, 1/n), DRAWS)
    metrics = {}
    for j, key in enumerate(ARMS):
        gap = loss[:, j] - loss[:, 0]
        lower = np.quantile(counts @ gap / n, .05/6)
        metrics[key] = dict(brier=float(loss[:, j].mean()), hit=float(hit[:, j].mean()),
                            gain=float(gap.mean()), wins=int((gap > 0).sum()), lower=float(lower),
                            first8_gain=float((early[:, j]-early[:, 0]).mean()),
                            first16_gain=float((warm[:, j]-warm[:, 0]).mean()),
                            worst=float(gap.min()), by_source=gap.tolist())
    adoption = {k: mean(lambda r: r["adoption"][k]) for k in rows[0]["adoption"]}
    regret = {}
    for name in rows[0]["regret"]:
        entries = [rows[i]["regret"][name] for i in keep]
        if name.startswith("min"):
            regret[name] = min(entries)
        else:
            regret[name] = dict(mean_terminal=float(collapse([e["mean_terminal"] for e in entries]).mean()),
                                worst_terminal=max(e["worst_terminal"] for e in entries),
                                worst_prefix=max(e["worst_prefix"] for e in entries))
    return dict(services=sources, receivers=len(keep), texts=sum(roster[i]["held"] for i in keep),
                steps=sum(rows[i]["steps"] for i in keep), sources=n, metrics=metrics,
                adoption=adoption, regret=regret,
                support_domain=sum(roster[i]["support_domain"] for i in keep),
                held_domain=sum(roster[i]["held_domain"] for i in keep))


def score(repo, support, work):
    folder = Path(work)
    frozen = json.loads((HERE/"initial.json").read_text())
    check(program() == frozen["program"], "code")
    old, table = archive(support)
    check(frozen["support_archive"] == old["archive"], "support")
    with np.load(folder/"state.npz", allow_pickle=False) as f:
        state = {k: f[k] for k in f.files}
    check(stamp(state) == frozen["initial"], "local gram matrices")
    start = perf_counter()
    panels, _, _, inputs = cohorts(repo, scoring=True)
    check(inputs == old["inputs"], "input")
    loaded = perf_counter()
    rows, roster = [], frozen["roster"]
    for name, panel in panels.items():
        for held in panel.held:
            i = len(rows)
            check(roster[i]["panel"] == name and roster[i]["held"] == len(held) >= 16, "order")
            def get(k):
                v = table[k][:, :, i]
                return v.reshape(-1, *v.shape[2:])
            seq = [panel.data[j] for j in held]
            row = replay(seq, state["gram"][i], get("weights"), get("selected"), get("coefficients"))
            row["steps"] = sum(len(y) for _, y in seq)
            rows.append(row)
    check(len(rows) == len(roster), "coverage")
    report = {k: summarize(roster, rows, k) for k in GROUPS}
    reference = json.loads((PREVIOUS/"results.json").read_text())
    errors = []
    for k in GROUPS[:2]:
        p = reference["panels"][k]
        check(p["steps"] == report[k]["steps"] and p["dialogues"] == report[k]["texts"], "steps")
        for a, b in (("static_selected", "sparse"), ("static_no_group", "no_group")):
            for measure in ("brier", "hit"):
                errors.append(abs(report[k]["metrics"][a][measure] - p["metrics"][b][measure]))
    check(max(errors) <= EPS, "static path drift")
    flags = {}
    for k in GROUPS[:3]:
        panel = report[k]
        flags[k] = {}
        for j in PRIMARY:
            m = panel["metrics"][j]
            flags[k][j] = bool(m["gain"] >= .001 and m["wins"] > panel["sources"]/2 and m["lower"] > 0)
    timing = dict(load_s=loaded-start, replay_s=perf_counter()-loaded,
                  **json.loads((folder/"setup_time.json").read_text()))
    (folder/"timing.json").write_text(json.dumps(timing, sort_keys=True, indent=1)+"\n")
    return dict(program=frozen["program"], panels=report, gates=flags, draws=DRAWS,
                static_error=max(errors), path_count=len(rows)*old["rounds"]*2)


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), sort_keys=True, indent=1, allow_nan=False))
