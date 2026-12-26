"""Readout fitting with normalized messages and a separate row-by-row equivalent."""
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent/"greedy"))

from aggregate import MODES, design, dictionary, dispatch, receive
from evaluate import compare, tick
from fit import digest
from replay import PIN, check, sha, verified, write
from sequence import fit as select


def central(data, u, mode, count):
    # Calculate reference weights independently, including the two-source removal.
    take = data.teacher < count
    x, y = design(data.x[take], u), np.eye(data.actions)[data.y[take]]
    teacher, groups = data.teacher[take], data.group[take]
    weight = np.zeros(len(x))
    coverage = []
    for t in range(count):
        mask = teacher == t
        size = int(mask.sum())
        ids = sorted(set(groups[mask]))
        mass = size
        if mode in ("source", "both"):
            mass = len(x)/(2 if count == 2 or t == 2 else 4)
        for task in ids:
            where = mask & (groups == task)
            if mode in ("task", "both"):
                weight[where] = mass/len(ids)/int(where.sum())
            else:
                weight[where] = mass/size
        coverage.append({"rows": size, "groups": len(ids), "mass": float(mass),
                         "largest": float(weight[mask].max()),
                         "effective": float(mass**2/(weight[mask]@weight[mask]))})
    check(abs(weight.sum()-len(weight)) < 1e-8 and weight.min() > 0, "mass")
    mat = x.T@(x*weight[:, None])+4*np.eye(x.shape[1])
    rhs = x.T@(y*weight[:, None])
    b = np.linalg.solve(mat, rhs)
    return [b[:len(u)].copy(), u, b[len(u):].copy()], coverage


def inspect(model, direct, dev):
    from compact import q24
    from optimizers import infer
    errors = [float(np.max(np.abs(a-b))) for a,b in zip(model, direct, strict=True)]
    check(max(errors) < 1e-8, "central difference")
    return {"maximum": max(errors),
            "different_q24": sum(int(np.count_nonzero(q24(a) != q24(b))) for a,b in zip(model, direct)),
            "different_dev": int(np.count_nonzero(infer(dev.x, model) != infer(dev.x, direct)))}


def train(folder, dom, ref):
    from compact import development, identity, score
    from optimizers import infer
    cols, data, dev = development(folder/"taudata", dom)
    check(identity(dom, cols) == ref["manifest"], "changed projection")
    previous = json.loads((HERE.parent/"greedy"/"sequential.json").read_bytes())["rows"][dom]["greedy"]
    t = tick()
    base, _ = select(data)
    select_ns = (tick()-t).tolist()
    check(previous["digest"] == digest(base), "different dictionary")
    u = base[1]
    key = dictionary(ref["manifest"], u)
    times = {m: [] for m in MODES}
    result = {}
    for r in range(-1, 8):
        j = r % 4
        order = MODES[j:]+MODES[:j]
        if r >= 4:
            order = order[::-1]
        for pos, mode in enumerate(order):
            start = tick()
            messages = dispatch(data, u, key, mode in ("task", "both"))
            middle = tick()
            model = receive(messages, key, u, data.actions, mode, range(3))
            finish = tick()
            if r >= 0:
                check(digest(model) == result[mode]["digest"], "different run")
                times[mode].append({"position": pos, "send_ns": (middle-start).tolist(),
                                    "receive_ns": (finish-middle).tolist(), "total_ns": (finish-start).tolist()})
                continue
            first = receive(messages[:2], key, u, data.actions, mode, range(2))
            # Clear the incoming contribution and normalize again, then restore in a new order.
            active = dict(enumerate(messages))
            removed = active.pop(2)
            deleted = receive(list(active.values())[::-1], key, u, data.actions, mode, range(2))
            restored = receive([removed, active[1], active[0]], key, u, data.actions, mode, range(3))
            check(digest(deleted) == digest(first) and digest(model) == digest(restored), "replay")
            direct, coverage = central(data, u, mode, 3)
            prior, _ = central(data, u, mode, 2)
            result[mode] = {"digest": digest(model), "removed": digest(deleted),
                            "coverage": coverage, "dev": score(dev, infer(dev.x, model)),
                            "first_two": inspect(deleted, prior, dev), "all_three": inspect(model, direct, dev),
                            "bytes": [len(msg) for msg in messages]}
            if mode == "row":
                result[mode]["original"] = inspect(model, base, dev)
            print(dom, mode, result[mode]["dev"]["old"], result[mode]["dev"]["new"], flush=True)
    med = {m: {field: [median(r[field][i] for r in times[m]) for i in (0,1)]
               for field in ("send_ns", "receive_ns", "total_ns")} for m in MODES}
    return result, {"dictionary_with_row_fit_ns": select_ns, "runs": times, "medians": med}


def measure(folder, dom, ref, lock):
    from compact import development, batch, score
    from optimizers import infer
    from prefix import load
    cols, data, _ = development(folder/"taudata", dom)
    ref_bp = ref["methods"]["full_bp"]["selected"]
    with np.load(folder/"rebuilt"/(dom+".npz"), allow_pickle=False) as src:
        names = [f"full_bp_{ref_bp}_{i}" for i in range(3)]
        bp = [src[n] for n in names]
    check(digest(bp) == [ref["digest"][n] for n in names], "BP checkpoint")
    base, _ = select(data)
    u = base[1]
    key = dictionary(ref["manifest"], u)
    models, central_preds = {}, {}
    for m in MODES:
        messages = dispatch(data, u, key, m in ("task", "both"))
        models[m] = receive(messages, key, u, data.actions, m, range(3))
        check(digest(models[m]) == lock[m]["digest"], "unregistered model")
        central_preds[m] = central(data, u, m, 3)[0]
    models["full_bp"], models["greedy"] = bp, base
    test = batch(load(folder/"taudata", dom, ("score",)), cols)
    preds = {m: infer(test.x, model) for m, model in models.items()}
    scores = {m: score(test, y) for m, y in preds.items()}
    old = json.loads((HERE.parent/"greedy"/"sequential_scores.json").read_bytes())[dom]["scores"]
    for k in ("full_bp", "greedy"):
        check(scores[k] == old[k], "prior score")
    return {"scores": scores, "vs": {m: {k: compare(test, preds[m], preds[k])
                                      for k in ("full_bp", "greedy")} for m in MODES},
            "different_central": {m: int(np.count_nonzero(preds[m] != infer(test.x, v)))
                                  for m,v in central_preds.items()},
            "passes": {m: all(scores[m][t] >= scores["full_bp"][t] for t in ("old","new","o4"))
                       for m in MODES}}


def main(mode, folder):
    ref = verified(folder)
    from prefix import DOMAINS
    names = ("PLAN.md", "aggregate.py", "run.py", "../greedy/sequential.json",
             "../greedy/sequential_scores.json", "../greedy/sequence.py", "../interaction.py",
             "../fit.py", "../replay.py", "../evaluate.py")
    inputs = {"inputs": PIN, "code": {k: sha(HERE/k) for k in names}, "numpy": np.__version__}
    if mode == "train":
        fits, timings = {}, {}
        for dom in DOMAINS:
            fits[dom], timings[dom] = train(folder, dom, ref[dom])
        write(folder/"weighted.json", {**inputs, "fits": fits})
        write(folder/"weighted_time.json", timings)
        return
    check(mode == "measure", "train or measure")
    p = json.loads((HERE/"weighted.json").read_bytes())
    selected = p.pop("fits")
    check(p == inputs, "changed materials")
    report = {"lock": sha(HERE/"weighted.json")}
    for dom in DOMAINS:
        report[dom] = measure(folder, dom, ref[dom], selected[dom])
        print(dom, report[dom]["passes"])
    write(folder/"weighted_scores.json", report)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]).resolve())
