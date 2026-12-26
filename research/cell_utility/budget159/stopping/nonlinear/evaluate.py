"""Reproduce model choices, score per task, and compare matched training costs."""
from fractions import Fraction
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter_ns, process_time_ns

import numpy as np
from threadpoolctl import threadpool_info

from fit import digest, sources
from interaction import EDITS, edit
from replay import HERE, PIN, check, sha, verified, write

NAMES = ("direct", "full_bp", *EDITS)
UNITS = ("wall", "cpu")


def tick():
    return np.array([perf_counter_ns(), process_time_ns()], dtype=np.int64)


def once(name, data, dev, old, prior, ref, lock):
    from compact import score
    from optimizers import infer, candidate
    # Pause the active timer for snapshot copies and development-set scoring.
    elapsed = np.zeros(2, dtype=np.int64)
    start = tick()
    if name in EDITS:
        params, info = edit(name, data)
        accepted = elapsed = tick()-start
        chosen = [v.copy() for v in params]
        quality = score(dev, infer(dev.x, params))
        including = tick()-start
        check(quality == lock[name]["dev"] and digest(chosen) == lock[name]["digest"], name)
        check(json.loads(json.dumps(info)) == lock[name]["info"], "changed features")
    else:
        points = {}
        cursor = start
        for k, params in candidate(name, data, old, prior):
            elapsed += tick()-cursor
            snap = [v.copy() for v in params]
            points[k] = (score(dev, infer(dev.x, snap)), snap, elapsed.copy())
            cursor = tick()
        selected = max(points, key=lambda i: points[i][0]["old"]+points[i][0]["new"])
        quality, chosen, accepted = points[selected]
        including = tick()-start
        check(selected == ref["methods"][name]["selected"], "reference selection")
        for k, (metrics, snap, _) in points.items():
            check(metrics == ref["methods"][name]["dev"][str(k)], "reference dev")
            check(digest(snap) == [ref["digest"][f"{name}_{k}_{j}"] for j in range(len(snap))],
                  "reference weights")
    return chosen, {"selected_ns": accepted.tolist(), "training_ns": elapsed.tolist(),
                    "including_dev_ns": including.tolist()}


def compare(test, trial, baseline):
    from prefix import TEACHERS
    out = {}
    for t, name in enumerate(TEACHERS):
        keep = test.teacher == t
        groups = test.group[keep]
        counts = np.bincount(groups)
        change = (trial[keep] == test.y[keep]).astype(int)-(baseline[keep] == test.y[keep])
        wins = np.bincount(groups, weights=change).astype(int)
        rows = [[int(g), int(wins[g]), int(counts[g])] for g in np.flatnonzero(counts)]
        delta = sum(Fraction(w, n) for _, w, n in rows)/len(rows)
        out[name] = {"mean": float(delta), "exact": str(delta),
                     "up_equal_down": [sum(int(w > 0)-int(w < 0) == s for _, w, _ in rows)
                                       for s in (1, 0, -1)], "tasks": rows}
    out["old"] = str((Fraction(out["claude"]["exact"])+Fraction(out["gpt"]["exact"]))/2)
    return out


def bench(root, dom, ref, lock):
    from compact import development, identity, moments, solve
    start = tick()
    cols, data, dev = development(root/"taudata", dom)
    prepared = tick()
    before = data.subset(data.teacher < 2)
    old = moments(before.x, before.y, before.actions)
    prior = solve(old)
    done = tick()
    check(identity(dom, cols) == ref["manifest"], "domain coordinates")
    runs = {n: [] for n in NAMES}
    models = {}
    for rnd in range(-1, 2*len(NAMES)):
        offset = rnd % len(NAMES)
        order = NAMES[offset:]+NAMES[:offset]
        if rnd >= len(NAMES):
            order = order[::-1]
        for i, name in enumerate(order):
            chosen, row = once(name, data, dev, old, prior, ref, lock)
            models[name] = chosen
            if rnd >= 0:
                row["index"] = i
                row["with_prep_ns"] = (done-start+row["selected_ns"]).tolist()
                runs[name].append(row)
    table = {}
    for name, rows in runs.items():
        check(sorted(r["index"] for r in rows) == sorted(list(range(len(NAMES)))*2), "position")
        table[name] = {key: [median(r[key][i] for r in rows) for i in range(2)]
                       for key in rows[0] if key.endswith("_ns")}
    return models, {"features_ns": (prepared-start).tolist(), "prior_ns": (done-prepared).tolist(),
                    "bp_step": ref["methods"]["full_bp"]["selected"], "median": table, "runs": runs}


def main(root):
    reference = verified(root)
    from compact import batch, score
    from optimizers import infer
    from prefix import DOMAINS, load
    timing = {"units": UNITS, "numpy": np.__version__, "python": platform.python_version(),
              "threads": [{k: t[k] for k in ("internal_api", "num_threads", "version")}
                          for t in threadpool_info()]}
    scores = {"lock": sha(HERE/"edits.json")}
    lock = json.loads((HERE/"edits.json").read_bytes())
    check(lock["inputs"] == PIN and lock["sources"] == sources(), "study changed")
    pub = json.loads((root/"pinned"/"test.json").read_bytes())
    for dom in DOMAINS:
        ref = reference[dom]
        models, now = bench(root, dom, ref, lock[dom])
        test = batch(load(root/"taudata", dom, ("score",)), ref["columns"])
        pred = {k: infer(test.x, v) for k, v in models.items()}
        results = {k: score(test, v) for k, v in pred.items()}
        for control in ("direct", "full_bp"):
            check(results[control] == pub[dom][control]["selected"], "control mismatch")
        diffs = {k: {c: compare(test, pred[k], pred[c])
                     for c in ("full_bp", "direct", "frozen") if c != k} for k in EDITS}
        passed = {}
        for k in EDITS:
            x = diffs[k]["full_bp"]
            passed[k] = all(Fraction(z) >= 0 for z in (x["old"], x["mini"]["exact"], x["o4"]["exact"]))
        scores[dom] = {"tasks": len(set(test.group)), "events": len(test.y), "metrics": results,
                       "vs": diffs, "quality_gate": passed}
        now["joint_gate"] = {k: passed[k] and now["median"][k]["selected_ns"][0] <
                              now["median"]["full_bp"]["selected_ns"][0] for k in EDITS}
        timing[dom] = now
        print(dom, passed, now["joint_gate"], flush=True)
    write(root/"scores.json", scores)
    write(root/"timing.json", timing)


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    main(folder)
