"""No score labels during fitting. Verify selected parameters on each ordered repeat."""
from pathlib import Path
import json
import sys
from statistics import median

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = list(map(str, (ROOT, ROOT/"greedy", ROOT/"paths")))
from evaluate import tick, compare
from fit import digest
from history import Stream, expand
from interaction import readout
from replay import verified, PIN, check, sha, write
from replay_paths import path, pool, effect
from sequence import fit

DIRECT = ("none", "clock", "previous", "both")
BP = "expanded_bp"


def features(data, name):
    return expand(data, "both" if name == BP else name)


def online(data):
    out = []
    agent = Stream()
    for sl in data.blocks():
        agent.reset()
        out.extend(agent.before(x) for x in data.x[sl])
    check(np.array_equal(np.array(out), expand(data, "both")), "online mismatch")


def direct(data, name):
    base, _ = fit(data)
    if name == "none":
        return base
    x = expand(data, name).astype(float)
    u = np.pad(base[1], ((0, x.shape[1]-data.x.shape[1]),(0,0)))
    return readout(x, np.eye(data.actions)[data.y], u, 4)


def gradient(data):
    from optimizers import adam_steps, loss_grad
    x = expand(data, "both").astype(float)
    y = np.eye(data.actions)[data.y]
    keep = data.teacher < 2
    a, b = x[keep], y[keep]
    w = np.linalg.solve(a.T@a+4*np.eye(x.shape[1]), a.T@b)
    params = [w, np.random.default_rng(528).normal(0,.1,(len(w),64)), np.zeros((64,data.actions))]
    yield from adam_steps(params, lambda p: loss_grad(x, y, p)[1])


def candidates(name, data, dev):
    from optimizers import infer
    from compact import score
    x = features(dev, name)
    t = tick()
    if name == BP:
        seq = gradient(data)
    else:
        seq = [(1, direct(data, name))]
    elapsed = np.zeros(2, dtype=np.int64)
    report, snapshots, timing = {}, {}, {}
    for k, params in seq:
        elapsed += tick()-t
        snapshots[k] = [a.copy() for a in params]
        timing[k] = elapsed.tolist()
        report[str(k)] = score(dev, infer(x, params))
        t = tick()
    best = max(snapshots, key=lambda k: report[str(k)]["old"]+report[str(k)]["new"])
    chosen = snapshots[best]
    meta = {"step": best, "dev": report, "digest": digest(chosen),
            "shapes": [list(v.shape) for v in chosen], "parameters": sum(v.size for v in chosen)}
    return meta, chosen, {"selected_ns": timing[best], "last_ns": elapsed.tolist()}


def development_data(folder, dom, ref):
    from compact import development, identity
    t = tick()
    cols, data, dev = development(folder/"taudata", dom)
    prep = tick()-t
    check(identity(dom, cols)==ref["manifest"], "projection change")
    online(data)
    online(dev)
    return data, dev, prep.tolist()


def training(folder, dom, ref):
    data, dev, prep = development_data(folder, dom, ref)
    rows, runs = {}, {"both": [], BP: []}
    for key in (*DIRECT, BP):
        item, _, _ = candidates(key, data, dev)
        rows[key] = item
        selected = item["dev"][str(item["step"])]
        print(dom, key, item["step"], selected["old"], selected["new"], flush=True)
    old = json.loads((ROOT/"greedy"/"sequential.json").read_bytes())["rows"][dom]["greedy"]
    check(rows["none"]["digest"] == old["digest"], "base")
    check(rows[BP]["shapes"] == rows["both"]["shapes"], "dimension")
    for j in range(8):
        for k in (("both", BP) if j % 2 == 0 else (BP, "both")):
            expected, _, timing = candidates(k, data, dev)
            check(expected == rows[k], "inconsistent repeated fit")
            runs[k].append(timing)
    med = {k: {field:[median(t[field][i] for t in r) for i in (0,1)]
               for field in ("selected_ns","last_ns")} for k,r in runs.items()}
    return rows, {"common_ns": prep, "medians": med, "runs": runs}


def evaluation(folder, dom, ref, fitted):
    from compact import batch, score
    from optimizers import infer
    from prefix import load
    data, dev, _ = development_data(folder, dom, ref)
    models = {}
    for k in (*DIRECT, BP):
        row, weights, _ = candidates(k, data, dev)
        check(row == fitted[k], "unregistered "+k)
        models[k] = weights
    with np.load(folder/"rebuilt"/(dom+".npz"), allow_pickle=False) as src:
        step = ref["methods"]["full_bp"]["selected"]
        keys = [f"full_bp_{step}_{i}" for i in range(3)]
        models["full_bp"] = [src[k] for k in keys]
    check(digest(models["full_bp"]) == [ref["digest"][k] for k in keys], "old BP")
    raw = load(folder/"taudata", dom, ("score",))
    outcome = {}
    for t, g, r, ok in zip(raw.source, raw.group, raw.trial, raw.success, strict=True):
        check(outcome.setdefault((t,g,r),bool(ok))==ok, "mixed")
    test = batch(raw, ref["columns"])
    online(test)
    blocks = list(test.blocks())
    successful = [b for b in blocks if outcome[test.teacher[b.start], test.group[b.start], test.trial[b.start]]]
    pred = {k:infer(features(test, "none" if k=="full_bp" else k), model) for k,model in models.items()}
    rows = {k: score(test, p) for k,p in pred.items()}
    pp = {k:{b.start:path(test.y, p, b) for b in blocks} for k,p in pred.items()}
    paths = {k:{s:pool([v[b.start] for b in chosen])
                for s, chosen in (("all",blocks), ("successful",successful))} for k,v in pp.items()}
    previous = json.loads((ROOT/"paths"/"paths.json").read_bytes())[dom]
    for k, past in (("none","greedy"),("full_bp","full_bp")):
        check(paths[k] == previous["paths"][past]["pooled"], "old behavior")
    comparisons = {}
    for k in ("none", "clock", "previous", "both", BP):
        comparisons[k] = {}
        for c in ("none", "full_bp", BP):
            if k == c:
                continue
            paired = effect(successful, test.group, pp[k], pp[c])
            contrasts = compare(test, pred[k], pred[c])
            passed = all(rows[k][j] >= rows[c][j] for j in ("old","new","o4"))
            comparisons[k][c] = {"actions": contrasts, "prefix": paired, "action_gate": passed}
    print(dom, [(k, v["successful"]["full"], v["successful"]["mean_fraction"])
                for k,v in paths.items()], flush=True)
    return {"actions":rows, "paths":paths, "comparisons":comparisons}


def main(mode, directory):
    reference = verified(directory)
    from prefix import DOMAINS
    names = ("PLAN.md", "history.py", "experiment.py", "../replay.py", "../fit.py",
             "../paths/replay_paths.py", "../paths/paths.json", "../interaction.py", "../evaluate.py",
             "../greedy/sequence.py", "../greedy/sequential.json")
    settings = {"code":{p:sha(HERE/p) for p in names}, "inputs":PIN, "numpy":np.__version__}
    if mode == "train":
        selections, times = {}, {}
        for dom in DOMAINS:
            selections[dom], times[dom] = training(directory, dom, reference[dom])
        write(directory/"memory.json", {**settings, "selections":selections})
        write(directory/"memory_time.json", times)
    else:
        check(mode=="evaluate", "expected train or evaluate")
        lock = json.loads((HERE/"memory.json").read_bytes())
        selected = lock.pop("selections")
        check(lock == settings, "changed program")
        scores = {"lock":sha(HERE/"memory.json")}
        for dom in DOMAINS:
            scores[dom] = evaluation(directory, dom, reference[dom], selected[dom])
        write(directory/"memory_eval.json", scores)


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]).resolve())
