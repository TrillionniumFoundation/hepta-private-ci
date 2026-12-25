"""Revalue the frozen stopping policies. The supply file and the evaluator use distinct fields."""
import os
import json
import time
from pathlib import Path

from tree_policy import (torch, np, initialize, Law, Book, require, read, check_sources, digest, DESIGN)
from tree_risk import CUTOFF, Panel
from tree_safe_eval import codes, lookup
from tree_exit import ARMS, metrics, price, switch, decode
from tree_reserve import sample, reconstruct, load, quantize

NAMES = ("train", "dev", "train_more", "dev_more")


def samples(root):
    # Rebuild the random partition independently to recover weights, never a policy input.
    rng = np.random.default_rng(90271)
    seen, rest = sample(root)
    panels = {}
    for name, k, old, (extra, people) in zip(NAMES[:2], (384, 768), seen, rest, strict=True):
        d = load(root, name)
        ids = d["ids"]
        take = np.concatenate([rng.choice(np.flatnonzero(ids == g), k, replace=False) for g in np.unique(ids)])
        rng.shuffle(take)
        require(np.array_equal(quantize(d, take), old) and len(ids) == len(old)+len(extra), "partition")
        panels[name] = (old, ids[take])
        panels[name+"_more"] = (extra, people)
    return panels


def weights(ids):
    _, group, n = np.unique(ids, return_counts=True, return_inverse=True)
    return 1./(len(n)*n[group]), [(group == j)/count for j, count in enumerate(n)]


def panel_for(train, rows):
    return Panel(reconstruct(train, rows), slice(CUTOFF, None), "cpu")


def individual(performance):
    return {k:dict(average=float(v.mean()), worst=float(v.min()), best=float(v.max()),
                   positive=int((v > 1.e-12).sum()), negative=int((v < -1.e-12).sum()))
            for k, v in performance.items()}


CONTRAST = [("calendar", "on"), ("adaptive", "calendar"), ("adaptive", "on"), ("joint", "fraction"),
            ("joint", "adaptive"), ("joint", "on"), ("first", "on"), ("fraction", "on")]


def value(net, train, frozen, raw, groups, reference):
    panel = panel_for(train, raw)
    law = Law(panel.tree)
    book = Book(net, panel, law)
    ids, missing = lookup(frozen["codes"], codes(panel)[:3])
    w, paid = weights(groups)
    result = dict(n=law.n, groups=len(paid), nodes=law.tree.width, missing=list(map(len, missing)))
    if any(missing):
        return result
    people = {k:np.zeros(len(paid)) for k in ARMS}
    records = []
    gap = 0.
    for i, model in enumerate(frozen["models"]):
        book.select(i)
        reports = {}
        for k in ARMS:
            plan = switch(decode(model["actions"][k]), ids)
            a, y = metrics(book, plan, w)
            reports[k] = a
            if reference == "train":
                v = model["metrics"][k]
                for key in ("ce", "mean", "cost", "reads"):
                    gap = max(gap, abs(a[key]-v[key]))
                require(a["delivered"] == v["delivered"], "timing")
            if isinstance(reference, list) and k in ("on", "fraction"):
                b = reference[i]["rows"]["on" if k == "on" else "recursive"]
                gap = max(gap, abs(a["ce"]-b["metrics"][3]))
            people[k] += np.array([price(law, y, plan["stop"], x) for x in paid])/len(DESIGN)
        records.append(reports)
    require(gap < 2.e-12 and len(records) == len(DESIGN), "original CE")
    result.update(gap=gap, models=records,
                  paired=individual({k+"-"+j:people[k]-people[j] for k, j in CONTRAST}))
    return result


@torch.no_grad()
def run(root):
    start = time.monotonic()
    files = ("tree-exit-plans.json", "tree_exit_eval.py", "tree_exit.py", "tree_reserve.py",
             "tree_safe_eval.py", "tree-policy-evaluation.json", "tree-policy-plans.json", "tree-cpu.json")
    sig = {k:digest(k) for k in files}
    frozen = read(files[0])
    check_sources(frozen)
    net, train, _ = initialize(False)
    require(frozen["codes"] == codes(train)[:3], "tree")
    inputs = samples(root)
    results = {}
    for name in NAMES:
        ref = read("tree-policy-evaluation.json")["reports"] if name == "dev" else name
        results[name] = value(net, inputs["train"][0], frozen, *inputs[name], ref)
        print(name, results[name]["n"], results[name]["missing"], round(time.monotonic()-start, 2), flush=True)
    require(all(digest(k) == v for k, v in sig.items()), "fixed sources")
    with Path("tree-exit-evaluation.json").open("x") as f:
        json.dump(dict(sources=sig, panels=results, seconds=time.monotonic()-start), f,
                  sort_keys=True, allow_nan=False, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    run(Path(os.environ["GRID_ROOT"]))
