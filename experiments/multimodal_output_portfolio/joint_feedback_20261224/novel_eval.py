"""Forward deployment on the fourth script and diagnostic replay on old groups."""
import json
import os
from pathlib import Path

import numpy as np

from av_data import (assemble, counts, digest, distance, dump, encodings, experts, identity,
                     load, projection, weights)
from av_eval import summarize, q24, compare, baselines
from av_opt import cases
from novel_train import choices, task, unfamiliar
from resource_opt import require

FOCUS = "script_guard_distance_forward"
PRIMARY = ("ordinary_open_distance_forward", "script_open_distance_forward")
GROUPS = ("valid", "test", "transfer", "intensity", "low", "medium", "high")


def scenario(root, name, info):
    if name in GROUPS[:3]:
        return load(root, GROUPS.index(name)+1)
    with np.load(root/"novel"/"intensity.npz", allow_pickle=False) as sample:
        data = dict(sample)
    require(identity(data) == info["data"], "intensity")
    keep = np.ones(len(data["people"]), bool) if name == "intensity" else \
        data["strength"] == GROUPS[4:].index(name)
    return tuple(data[k][keep] for k in ("people", "x", "y"))


def apply_tables(root, lock):
    decisions = {}
    for key, (calibration, protection, name, spec) in choices():
        record = lock["policies"][key]
        path = root/"tables"/(name+".npy") if record["reused"] else root/"novel"/(key+".npy")
        require(digest(path) == record["table"], "table")
        x = np.load(path, allow_pickle=False)
        decisions[key] = calibration, protection, name, spec, x
        if record["reused"]:
            u = x.copy()
            u[::4] = 0.
            decisions["ordinary_drop_"+name] = calibration, "drop", name, spec, u
    return decisions


def comparisons(table, ids, confirm):
    pairs = [(FOCUS, s) for s in (
        *PRIMARY, "ordinary_drop_distance_forward", "ordinary_guard_distance_forward",
        "script_guard_single_forward", "script_guard_raw_feedback_forward",
        "script_guard_phase_feedback_forward", "script_guard_hx_feedback_forward",
        "script_guard_distance_fixed", "script_guard_distance_neutral")]
    for k in dict(cases()):
        pairs += [("ordinary_drop_"+k, "ordinary_open_"+k),
                  ("ordinary_guard_"+k, "ordinary_drop_"+k),
                  ("script_guard_"+k, "script_open_"+k),
                  ("script_guard_"+k, "ordinary_guard_"+k)]
    result = {}
    for a, b in pairs:
        if a+"__"+b in result:
            continue
        d = compare(table[a], table[b], ids)
        if confirm and a == FOCUS and b in PRIMARY:
            d["primary_adjusted_p"] = min(1., 2*d["two_sided_sign_p"])
        result[a+"__"+b] = d
    return result


def panel(root, name, frozen, info, tables, rules):
    people, x, y = load(root, 0)
    ids, obs, target = scenario(root, name, info)
    require(not set(ids) & set(people), "held out")
    novel = unfamiliar(obs, x)
    # All seven panels are homogeneous by early support. Do not pool across them.
    require(novel.all() or not novel.any(), "mixed batch requires separate routing")
    active = bool(novel.all())
    w = weights(people)
    z, status = encodings(projection(x, w)(obs))
    p = experts(w, x, y, obs)
    data, _ = assemble(ids, weights(ids), p, target, z, rules)
    d = np.array(rules["scale"])
    cut = root/"novel"/"thresholds.npy"
    require(digest(cut) == frozen["inputs"]["thresholds"], "distance bins")
    other = dict(data, distance=np.searchsorted(np.load(cut, allow_pickle=False),
                                                distance(data["q"][:, :, :2, :2])))
    test = {}
    scores = {}
    traces = []
    for key, item in tables.items():
        cal, guard, base, spec, x = item if active else tables["ordinary_open_"+item[2]]
        sample = data if cal == "ordinary" else other
        prob = task(sample, spec, guard != "open")
        record, net, loss = summarize(prob, sample, d, x)
        if guard != "open":
            require((x[::4] == 0.).all() and
                    abs(loss[:, 0]-sample["q"][:, 0, 2, 2]*d[0]).max() < 1.e-12, "text floor")
        paths, err = q24(prob, x, net)
        record["max_q24_utility_error"] = err
        traces.append(paths)
        scores[key] = record
        test[key] = net, loss
    return dict(rows=len(ids), actors=len(set(ids)), unseen=int(novel.sum()), check=status,
                reference=baselines(data, d), ordinary=counts(data), script=counts(other),
                policies=scores, contrasts=comparisons(test, ids, name == "intensity")), \
        np.concatenate(traces)


def evaluate(root):
    frozen = json.loads(Path("novel-freeze.json").read_bytes())
    info = json.loads(Path("novel-panel.json").read_bytes())
    rules = json.loads((root/"rules.json").read_bytes())
    train = json.loads(Path("av-training.json").read_bytes())
    old = json.loads(Path("av-freeze.json").read_bytes())
    require(frozen["parent"] == digest("av-freeze.json") and
            train["gates"] == digest(root/"rules.json") and frozen["code"] == digest("novel_train.py")
            and old["inputs"] == digest("av-training.json") and frozen["design"] == digest("NOVEL.md")
            and info["code"] == digest("novel_inputs.py") and
            all(digest(k) == v for k, v in old["locked"].items()), "lock")
    table = apply_tables(root, frozen)
    rows, paths = {}, []
    old_score = json.loads(Path("av-results.json").read_bytes())
    for k in GROUPS:
        result, trace = panel(root, k, frozen, info, table, rules)
        rows[k] = result
        if k in GROUPS[:3]:
            for label, prior in old_score["groups"][k]["policies"].items():
                require(abs(result["policies"]["ordinary_open_"+label]["ce"]-prior["ce"]) < 1.e-11,
                        "baseline drift")
        print(k, result["rows"], result["unseen"], result["policies"][FOCUS]["ce"], flush=True)
        if k not in GROUPS[4:]:
            paths.append(trace)
    path = root/"novel"/"private.dat"
    t = np.concatenate(paths)
    t.tofile(path)
    # Keep old-panel diagnostics compact. All 135 alternatives are retained on the new panel.
    summary = {}
    for k in GROUPS:
        r = rows[k]
        if k != "intensity":
            summary[k] = dict(full=r["policies"][FOCUS],
                              controls={j: r["policies"][j]["ce"] for j in r["policies"]},
                              contrasts={j: r["contrasts"][j] for j in r["contrasts"]
                                         if j.startswith(FOCUS+"__")},
                              **{j: t for j, t in r.items() if j not in ("policies", "contrasts")})
        else:
            summary[k] = r
    return dict(groups=summary, code=digest(__file__), panel=digest("novel-panel.json"),
                freeze=digest("novel-freeze.json"), original=digest("av-results.json"),
                trace=digest(path), execution=dict(first=len(t), buy=len(t), stop=0))


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("novel-results.json"), evaluate(Path(os.environ["AV_CACHE"])))
