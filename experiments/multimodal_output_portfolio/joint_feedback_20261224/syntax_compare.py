"""Descriptive development contrasts. Only tuning subjects, same sampled units within each pair."""
from itertools import product
from pathlib import Path
import os

import numpy as np
from av_data import digest, dump, weights
from joint_dates import SEEDS
from resource_opt import require
from syntax_data import BODIES, MODES, load
from syntax_eval import LABELS, summarize
from verify_ewt import read


def masks(train, panel):
    def key(d):
        return np.column_stack((d["x"][:, :, :27].argmax(2), d["text"]))
    a, b = key(train), key(panel)
    result = {"all": np.ones(len(b), bool)}
    for tag, first in (("full", 0), ("suffix", 8)):
        old = set(map(tuple, a[:, first:]))
        seen = np.array([tuple(row) in old for row in b[:, first:]])
        result["seen_"+tag] = seen
        result["new_"+tag] = ~seen
    return result


def read_scores(folder, name, panel, base, records):
    file = folder/("dev-"+name+".npy")
    a = np.load(file, allow_pickle=False)
    if name in base:
        stored = base[name]
    else:
        stored = records[name]
        require(stored["rows"] == digest(file), "locked scores")
    require(a.shape == (len(panel["ids"]), 4, len(LABELS)) and
            summarize(panel, a)["means"] == stored["means"], "means")
    return a


def compare(raw):
    # seed x speaker x date x metric. No recording or seed is an independent subject.
    require(raw.shape == (3, 4, 4, len(LABELS)), "comparison")
    q = raw.mean((0, 2))
    boot = q[np.array(list(product(range(4), repeat=4)))].mean(1)
    tail = np.quantile(boot, [.025, .975], axis=0, method="inverted_cdf")
    result = {}
    for j, k in enumerate(LABELS):
        result[k] = dict(change=float(q[:, j].mean()), lower=int((q[:, j] < -1.e-12).sum()),
                  higher=int((q[:, j] > 1.e-12).sum()), dates=raw[..., j].mean((0, 1)).tolist(),
                  resampling=tail[:, j].tolist(), seeds=raw[..., j].mean((1, 2)).tolist())
    return result


def report(root):
    panel = load(root, "dev")
    refs = read("syntax-dev-base.json")
    record = read("syntax-dev-eval.json")
    for table in (refs, record):
        require(all(digest(k) == v for k, v in table["sources"].items()), "development source")
    folder = root/"structured"
    ids = panel["ids"]
    people = np.unique(ids)
    parts = masks(load(root, "train"), panel)
    groups = {}
    count = {}
    score = {}
    for s, select in parts.items():
        require(np.array_equal(np.unique(ids[select]), people), "full representation")
        groups[s] = [np.flatnonzero(select & (ids == i)) for i in people]
        size = list(map(len, groups[s]))
        count[s] = dict(n=sum(size), people=len(people), smallest=min(size), largest=max(size))
    for name in ("uniform", "counts", *record["models"]):
        a = read_scores(folder, name, panel, refs["baselines"], record["models"])
        score[name] = {s: np.stack([a[ix].mean(0) for ix in group]) for s, group in groups.items()}
    out = {}
    for s in parts:
        m = {}
        for b, mode in product(BODIES, MODES):
            name = b+"_"+mode
            m[name] = np.stack([score[name+"_"+str(k)][s] for k in SEEDS])
        for name in ("counts", "uniform"):
            m[name] = np.broadcast_to(score[name][s], m["leak_all"].shape)
        average = {key: dict(zip(LABELS, raw.mean((0, 1, 2)).tolist())) for key, raw in m.items()}
        paired = {}
        for b in BODIES:
            row = m[b+"_all"]
            names = [b+"_text", "uniform"]
            if s == "all":
                names.extend([b+"_"+mode for mode in MODES[2:]]+["counts"])
            if b == "centered":
                names += ["leak_all", "gru_all"]
            paired[b] = {key: compare(row-m[key]) for key in names}
        if s != "all":
            paired = {b: {j: {k: v for k, v in row.items() if k in
                     ("nll", "exact_hit", "marginal_char", "mixed_hit")} for j, row in tab.items()}
                     for b, tab in paired.items()}
        out[s] = dict(average=average, paired=paired)
        print(s, count[s])
        for b in BODIES:
            x = paired[b][b+"_text"]["nll"]
            print(b, round(average[b+"_all"]["nll"], 6), round(x["change"], 6), x["lower"])
    return dict(parts=out, counts=count, sources={k: digest(k) for k in
                ("syntax_compare.py", "syntax-dev-base.json", "syntax-dev-eval.json", "syntax-fits.json")})


if __name__ == "__main__":
    dump(Path("syntax-dev-compare.json"), report(Path(os.environ["GRID_ROOT"])))
