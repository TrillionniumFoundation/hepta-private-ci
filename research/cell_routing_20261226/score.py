"""One-way score pass on the pinned public development panel."""

from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import BASE, BINS, DOMAINS, EDGES, HERE, TEACHERS, load, require
from routes import ALL, accuracy, all_edges, code_hashes, key, predict

LOCK = "249cff012740842220ce9dc4192129606a7341aab8fa8be9052a27b656709b63"
FIELDS = ("reply", "tool", "reply_hit", "tool_hit", "miss_tool")
ARMS = ("chosen", "shared", "all", "uniform", "single", "reply")


def counts(data, preds):
    n = len(preds)
    require(n > 0, "empty comparator")
    rows = []
    for group in np.unique(data.group):
        idx = data.group == group
        y = data.y[idx]
        p = np.stack([pred[idx] for pred in preds])
        reply, tool = int(sum(y == 0)), int(sum(y != 0))
        rows.append([reply*n, tool*n, int(((p == y) & (y == 0)).sum()),
                     int(((p == y) & (y != 0)).sum()), int(((p == 0) & (y != 0)).sum())])
    return rows


def mean(a):
    return sum(a, Fraction()) / len(a)


def metrics(table):
    return [mean([(Fraction(c+d, a+b), Fraction(d, b or 1), Fraction(c, a or 1))[j]
                  for a,b,c,d,_ in table if (a+b, b, a)[j]]) for j in range(3)]


def score_fold(panel, target, desc, models):
    require(set(models.files) == set(desc["models"]) and len(models.files) == len(set(models.files)),
            "model set")
    weights = {n: models[n] for n in models.files}
    for n, w in weights.items():
        require(w.shape[1] == panel.actions and sha256(w.tobytes()).hexdigest() == desc["models"][n],
                "unexpected weights")
    chosen = tuple(desc["selected"])
    new = panel.subset(panel.source == target)
    old = panel.subset(panel.source != target)
    require(set(old.group) == set(new.group), "unpaired groups")

    def read(data, edges=(), single=None):
        return predict(data.x, edges, weights[single or key(edges)])

    uniform = all_edges(len(chosen))
    chosen_p, shared_p = read(new, chosen), read(new)
    arms = [[chosen_p], [shared_p], [read(new, ALL)],
            [read(new, e) for e in uniform], [read(new, single=desc["best_single"])],
            [np.zeros_like(new.y)]]
    panel_counts = {name: counts(new, preds) for name, preds in zip(ARMS, arms, strict=True)}
    summary = {name: metrics(t) for name, t in panel_counts.items()}
    new_score, tools, reply = summary["chosen"]
    require(new_score == accuracy(new, chosen_p), "inconsistent counting")
    old_score = [accuracy(old, read(old, e)) for e in (chosen, ())]
    keep = tools >= summary["shared"][1] and reply >= summary["shared"][2]
    passed = (all(new_score > summary[k][0] for k in ARMS[1:])
              and keep and old_score[0] >= old_score[1])
    ablation = {}
    for i in chosen:
        reduced = tuple(e for e in chosen if e != i)
        muted = new.x.copy()
        muted[:, BASE+i*BINS:BASE+(i+1)*BINS] = 0
        ablation[EDGES[i]] = [
            new_score - accuracy(new, predict(muted, chosen, weights[key(chosen)])),
            new_score - accuracy(new, read(new, reduced)),
        ]
    return {"held": panel_counts, "old": [counts(old.subset(old.source == s),
                    [read(old.subset(old.source == s), e)])
                    for e in (chosen, ()) for s in range(4) if s != target],
            "edge_ids": list(chosen), "uniform_size": len(uniform)}, {
        "pass": passed, "old": old_score, "drop_muted_refit": ablation,
        "new": summary, "rows": len(new.y), "groups": len(set(new.group)),
        "false_calls": [sum(r[0]-r[2] for r in panel_counts[a]) for a in ARMS[:2]],
    }


def run(data, weights, folder):
    raw = (HERE / "model_lock.json").read_bytes()
    require(sha256(raw).hexdigest() == LOCK, "bad model lock")
    state = json.loads(raw)
    require(state["code"] == code_hashes(), "changed source")
    target = Path(folder)
    target.mkdir(exist_ok=False)
    report = {}
    for d in DOMAINS:
        panel = load(data, d, ("score",))
        tables = {}
        for j, name in enumerate(TEACHERS):
            f = d + "_" + name
            with np.load(Path(weights)/(f + ".npz"), allow_pickle=False) as m:
                tables[name], report[f] = score_fold(panel, j, state["folds"][f], m)
        result = {"domain": d, "fields": FIELDS, "model_lock": LOCK, "folds": tables}
        (target / (d + ".json")).write_text(json.dumps(result, separators=(",", ":")) + "\n")
    (target / "results.json").write_text(json.dumps(report, default=str, indent=2) + "\n")
    for f, r in report.items():
        print(f, r["pass"], r["rows"], [round(100*float(r["new"][a][0]), 3) for a in ARMS],
              "old delta", round(100*float(r["old"][0]-r["old"][1]), 3))


if __name__ == "__main__":
    run(*sys.argv[1:])
