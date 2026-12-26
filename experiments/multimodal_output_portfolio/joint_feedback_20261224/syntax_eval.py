"""Matched legal-suffix controls and forecast evaluation, retaining each training seed."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
from av_data import digest, dump
from joint_dates import SEEDS
from resource_opt import require
from syntax_data import load, anchor, prepare, MODES, BODIES, PHYS
from syntax_fit import restore, tasks, sources
from syntax_law import grammar, decide, laws, marginal, factors, nll

DECISIONS = ("marginal", "exact", "legal", "mixed")
LABELS = ("nll", "brier", "letter_log", "invalid", *(k+"_"+j for k in DECISIONS for j in ("char", "hit")),
          "image", "energy", "motion")


def visible_codes(panel):
    g = grammar()
    a = panel["x"][:, :, :27].argmax(2)
    return [np.unique(a[:, :j], axis=0, return_inverse=True) for j in (4, 5, 6, 8)]


def associations(panel):
    out = np.zeros(len(panel["first"]), dtype=np.int64)
    for k in range(4):
        idx = np.flatnonzero(panel["first"] == k)
        out[idx] = [grammar().index[k][tuple(row)] for row in panel["text"][idx]]
    return out


def frequency(train):
    mapping = {}
    truth = associations(train)
    for prefixes, inv in visible_codes(train):
        for i, x in enumerate(prefixes):
            rows = np.flatnonzero(inv == i)
            k = train["first"][rows[0]]
            mapping[tuple(x)] = np.bincount(truth[rows], minlength=len(grammar().keys[k]))
    return mapping


def probability_scores(k, mass, target, labels):
    # Restrict to feasible suffixes in the shared batch, preserving original lexical tie order.
    chars = marginal(k, mass)
    action = decide(k, mass, chars)
    n = len(mass)
    at = np.arange(n)
    q = mass[at, labels]
    hit = chars[at[:, None], np.arange(8), target]
    require(q.min() > 0. and hit.min() > 0., "supported")
    out = [-np.log(q), .5+.5*(chars*chars).sum(2).mean(1)-hit.mean(1), -np.log(hit).mean(1)]
    lookup = grammar().index[k]
    raw = [lookup.get(tuple(v), -1) for v in action["marginal"]]
    out.append((np.array(raw) < 0) | (mass[at, raw] == 0))
    for label in DECISIONS:
        z = action[label] == target
        out.extend((z.mean(1), z.all(1)))
    return np.column_stack(out)


class Check:
    def __init__(self, panel):
        self.data = panel
        self.labels = associations(panel)
        self.batch = []
        for t, (u, key) in enumerate(visible_codes(panel)):
            for j, prefix in enumerate(u):
                i = np.flatnonzero(key == j)
                k = panel["first"][i[0]]
                require((panel["first"][i] == k).all(), "visible")
                self.batch.append((t, tuple(prefix), k, i))

    def measure(self, physical, p, counts=None):
        d = self.data
        y = d["text"]
        result = np.empty((len(y), 4, len(LABELS)))
        for t, prefix, k, index in self.batch:
            known = None
            if counts is not None:
                base = laws(k, p[index[:1], t])
                v = counts.get(prefix, np.zeros(base.shape[1]))
                known = (v+32.*base)/(v.sum()+32.)
            for j in range(0, len(index), 128):
                idx = index[j:j+128]
                mass = laws(k, p[idx, t]) if known is None else np.broadcast_to(known, (len(idx), known.shape[1]))
                result[idx, t, :-3] = probability_scores(k, mass, y[idx], self.labels[idx])
        for j, (a, b) in enumerate(PHYS):
            result[:, :, -3+j] = ((physical[:, :, a:b]-d["y"][:, None, a:b])**2).mean(2)
        require(np.isfinite(result).all() and result.min() >= -1.e-10, "scores")
        return result


def summarize(panel, a):
    dates = np.einsum("i,itj->jt", panel["w"], a)
    return dict(means=dict(zip(LABELS, dates.mean(1).tolist())), stages=dict(zip(LABELS, dates.tolist())))


def overlap(train, other):
    def strings(d):
        x = d["x"][:, :, :27].argmax(2)
        return np.column_stack((x, d["text"])).astype(np.uint8)
    old, new = strings(train), strings(other)
    out = {}
    for k, cutoff in (("input", slice(None, 8)), ("full", slice(None)), ("suffix", slice(8, None))):
        used = set(map(tuple, old[:, cutoff]))
        hit = [tuple(s) in used for s in new[:, cutoff]]
        out[k] = dict(count=int(sum(hit)), rate=float(other["w"] @ hit))
    return out


def baseline(root, stage):
    train = load(root, "train")
    d = load(root, stage)
    check = Check(d)
    freq = frequency(train)
    stats = prepare(train)
    q = factors(np.zeros((len(d["ids"]), 4, 43)), d["colors"])
    raw = d["x"].astype(float)
    a = anchor(raw, np.asarray(stats["prior"]), True)
    tab = {}
    dest = root/"structured"
    dest.mkdir(exist_ok=True)
    for tag, f in (("uniform", {}), ("counts", freq)):
        scores = check.measure(a, q, f)
        tab[tag] = summarize(d, scores)
        np.save(dest/(stage+"-"+tag+".npy"), scores, allow_pickle=False)
        print(tag, tab[tag]["means"], flush=True)
    constant = anchor(raw, np.asarray(stats["prior"]), False)
    fixed = [float(d["w"] @ ((constant[:, 0, a:b]-d["y"][:, a:b])**2).mean(1)) for a, b in PHYS]
    dump(Path(f"syntax-{stage}-base.json"), dict(stage=stage, n=len(raw), overlap=overlap(train, d),
         baselines=tab, constant=fixed, sources={k: digest(k) for k in ("syntax_eval.py", "syntax_law.py",
         "syntax_data.py", "spoken-train-panel.json", f"spoken-{stage}-panel.json", "SYNTAX_TRAIN.md")}))


@torch.inference_mode()
def forecast(model, panel):
    x = torch.from_numpy(panel["x"])
    z, out = (torch.cat(a) for a in zip(*(model(chunk) for chunk in x.split(128))))
    colors = torch.from_numpy(panel["colors"])
    target = torch.from_numpy(panel["target"])
    return factors(z.numpy(), panel["colors"]), out.numpy(), nll(z, colors, target).numpy()


def assess(name):
    net = restore(ROOT, name, RECORD)
    start = time.monotonic()
    p, v, likelihood = forecast(net, DATA)
    elapsed = time.monotonic()-start
    raw = CHECK.measure(v, p)
    gap = float(abs(likelihood-raw[..., 0]).max())
    require(gap < 1.e-10, "collapsed and expanded likelihood")
    path = ROOT/"structured"/(STAGE+"-"+name+".npy")
    np.save(path, raw, allow_pickle=False)
    report = summarize(DATA, raw)
    report.update(forecast_seconds=elapsed, error=gap, rows=digest(path))
    print(name, report["means"]["nll"], flush=True)
    return name, report


def evaluate(root, stage):
    global ROOT, STAGE, DATA, CHECK, RECORD
    torch.set_num_threads(1)
    ROOT, STAGE = root, stage
    RECORD = json.loads(Path("syntax-fits.json").read_bytes())
    require(RECORD["sources"] == sources(), "forecast sources")
    DATA = load(root, stage)
    CHECK = Check(DATA)
    with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as pool:
        records = dict(pool.map(assess, (k for k, _ in tasks())))
    groups = {}
    for body, mode in product(BODIES, MODES):
        k = body+"_"+mode
        parts = [records[k+"_"+str(seed)] for seed in SEEDS]
        groups[k] = {j: float(np.mean([row["means"][j] for row in parts])) for j in LABELS}
        print(k, [round(groups[k][label], 7) for label in ("nll", "exact_hit", "marginal_char",
                  "image", "energy", "motion")])
    dump(Path(f"syntax-{stage}-eval.json"), dict(stage=stage, models=records, average=groups, sources={
           k: digest(k) for k in ("syntax_eval.py", "syntax-fits.json", f"syntax-{stage}-base.json",
                                  f"spoken-{stage}-panel.json")}))


if __name__ == "__main__":
    torch.set_num_threads(1)
    method, stage = sys.argv[1:]
    require(method in ("baseline", "evaluate") and stage in ("dev", "test"), "protocol")
    (baseline if method == "baseline" else evaluate)(Path(os.environ["GRID_ROOT"]), stage)
