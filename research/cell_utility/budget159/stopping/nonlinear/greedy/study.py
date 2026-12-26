"""Freeze training, then score in a separate invocation using only the committed lock."""
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from replay import PIN, check, sha, verified, write
from fit import digest
from evaluate import compare, once, tick
from sequence import fit
from interaction import gains, edit

ARM = ("conditional", "greedy", "short", "full_bp")


def audit(data, model, info):
    x = data.x.astype(float)
    y = np.eye(data.actions)[data.y]
    w, u, v = model
    z = np.maximum(x@u, 0)
    a = np.column_stack([x, z])
    b = np.vstack([w, v])
    base = np.linalg.solve(x.T@x+4*np.eye(x.shape[1]), x.T@y)
    error = a@b-y
    delta = float(np.sum((x@base-y)**2)+4*np.sum(base*base)-np.sum(error**2)-4*np.sum(b*b))
    residual = float(np.max(np.abs(a.T@error+4*b)))
    diff = sum(info["drops"])-delta if "drops" in info else None
    check(residual < 1e-7 and (diff is None or abs(diff) < 1e-7), "wrong readout")
    return {"direct_drop": delta, "initial_sum": float(gains(x, y, z, 4).sum()),
            "telescoping_error": diff, "normal_residual": residual}


def selection(name, data):
    if name == "conditional":
        return edit(name, data)
    check(name in ("short", "greedy"), "method")
    return fit(data, 256 if name == "short" else None)


def material(root, dom, ref):
    from compact import development, identity, moments, solve
    prior_lock = json.loads((HERE.parent/"edits.json").read_bytes())
    t = tick()
    cols, data, dev = development(root/"taudata", dom)
    prev = data.subset(data.teacher < 2)
    old = moments(prev.x, prev.y, prev.actions)
    initial = solve(old)
    prep = (tick()-t).tolist()
    check(identity(dom, cols) == ref["manifest"], "column change")
    return prior_lock[dom], data, dev, old, initial, prep


def train(root, dom, ref):
    from optimizers import infer
    from compact import score
    previous, data, dev, _, _, _ = material(root, dom, ref)
    result = {}
    for name in ARM[:-1]:
        model, info = selection(name, data)
        pairs = {tuple(z) for z in info["pairs"]}
        row = {"digest": digest(model), "dev": score(dev, infer(dev.x, model)), "info": info,
               "overlap": len(pairs & {tuple(z) for z in previous["conditional"]["info"]["pairs"]}),
               **audit(data, model, info)}
        if name == "conditional":
            check(row["digest"] == previous[name]["digest"], "prior arm changed")
        result[name] = row
        print(dom, name, row["overlap"], row["initial_sum"], row["direct_drop"],
              row["dev"]["old"], row["dev"]["new"], flush=True)
    return result


def measure(root, dom, ref, lock):
    from compact import score, batch
    from prefix import load
    from optimizers import infer
    previous, data, dev, old, initial, prep = material(root, dom, ref)
    models, times = {}, {name: [] for name in ARM}
    for j in range(-1, 8):
        k = j % len(ARM)
        order = ARM[k:]+ARM[:k]
        if j >= len(ARM):
            order = order[::-1]
        for pos, name in enumerate(order):
            if name == "full_bp":
                model, timer = once(name, data, dev, old, initial, ref, previous)
                ns = timer["selected_ns"]
            else:
                t = tick()
                model, info = selection(name, data)
                ns = (tick()-t).tolist()
                check(digest(model) == lock[name]["digest"], name)
                check(json.loads(json.dumps(info)) == lock[name]["info"], "feature order")
            models[name] = model
            if j >= 0:
                times[name].append([pos, *ns])
    med = {k: [median(r[i] for r in rows) for i in (1, 2)] for k, rows in times.items()}
    test = batch(load(root/"taudata", dom, ("score",)), ref["columns"])
    pred = {k: infer(test.x, v) for k, v in models.items()}
    metrics = {k: score(test, v) for k, v in pred.items()}
    before = json.loads((HERE.parent/"scores.json").read_bytes())[dom]
    controls = ("conditional", "full_bp")
    for k in controls:
        check(metrics[k] == before["metrics"][k], "control changed")
    contrasts = {k: {c: compare(test, pred[k], pred[c]) for c in controls} for k in ("greedy", "short")}
    quality = {k: {c: all(metrics[k][m] >= metrics[c][m] for m in ("old", "new", "o4"))
                   for c in controls} for k in contrasts}
    joint = {k: quality[k]["full_bp"] and med[k][0] < med["full_bp"][0] for k in contrasts}
    print(dom, med, quality, flush=True)
    return ({"scores": metrics, "vs": contrasts, "quality": quality},
            {"prep_ns": prep, "order_wall_cpu_ns": times, "medians_ns": med, "joint": joint})


def main(mode, root):
    reference = verified(root)
    from prefix import DOMAINS
    names = ("PLAN.md", "study.py", "sequence.py", "../edits.json", "../interaction.py",
             "../fit.py", "../replay.py", "../evaluate.py", "../scores.json")
    materials = {"inputs": PIN, "numpy": np.__version__, "sources": {k: sha(HERE/k) for k in names}}
    if mode == "train":
        materials["rows"] = {dom: train(root, dom, reference[dom]) for dom in DOMAINS}
        write(root/"sequential.json", materials)
        return
    check(mode == "measure", "expected train or measure")
    lock = json.loads((HERE/"sequential.json").read_bytes())
    rows = lock.pop("rows")
    check(lock == materials, "changed inputs")
    report, runtime = {"lock": sha(HERE/"sequential.json")}, {}
    for dom in DOMAINS:
        report[dom], runtime[dom] = measure(root, dom, reference[dom], rows[dom])
    write(root/"sequential_scores.json", report)
    write(root/"sequential_time.json", runtime)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]).resolve())
