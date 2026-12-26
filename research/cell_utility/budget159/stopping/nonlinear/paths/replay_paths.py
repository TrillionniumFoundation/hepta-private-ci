"""Compare first departures without executing tasks. Rebuild model arms from training only."""
from collections import Counter, defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = list(map(str, (ROOT, ROOT/"weighted", ROOT/"greedy")))
from aggregate import dictionary, dispatch, receive
from fit import digest
from interaction import edit
from replay import check, sha, verified, write
from sequence import fit

SEQ_DIGEST = "0ce6356c52f274512b4d1a0dd939ff96dd1d5057d1b84982fc09ca9b741ebe1c"
SOURCE_NAMES = ("claude", "gpt", "mini", "o4")
TAGS = ("all","successful")


def models(folder, dom, ref):
    from compact import development, identity
    columns, data, _ = development(folder/"taudata", dom)
    check(identity(dom, columns) == ref["manifest"], "features")
    result = {}
    with np.load(folder/"rebuilt"/(dom+".npz"), allow_pickle=False) as archive:
        for name in ("prior", "direct", "head_adam", "full_bp"):
            if name == "prior":
                names = [name]
            else:
                chosen = ref["methods"][name]["selected"]
                names = [f"{name}_{chosen}_{i}" for i in range(3 if name=="full_bp" else 1)]
            model = [archive[k] for k in names]
            check(digest(model) == [ref["digest"][k] for k in names], "control")
            result[name] = model
    for name in ("frozen", "conditional"):
        model, _ = edit(name, data)
        check(digest(model) == json.loads((ROOT/"edits.json").read_bytes())[dom][name]["digest"], name)
        result[name] = model
    seq = json.loads((ROOT/"greedy"/"sequential.json").read_bytes())["rows"][dom]
    for name, width in (("greedy", None), ("short", 256)):
        model, _ = fit(data, width)
        check(digest(model) == seq[name]["digest"], name)
        result[name] = model
    u = result["greedy"][1]
    key = dictionary(ref["manifest"], u)
    locked = json.loads((ROOT/"weighted"/"weighted.json").read_bytes())["fits"][dom]
    for m in ("task", "source", "both"):
        packets = dispatch(data, u, key, m != "source")
        model = receive(packets, key, u, data.actions, m, range(3))
        check(digest(model) == locked[m]["digest"], m)
        result[m] = model
    return result


def keys(data, mode):
    state = {}
    for sl in data.blocks():
        prev = None
        for j in range(sl.start, sl.stop):
            raw = data.x[j].tobytes()
            if mode == "compact":
                state[j] = raw
            elif mode == "previous":
                state[j] = prev, raw
            elif mode == "clock":
                state[j] = j-sl.start, raw
            elif mode == "both":
                state[j] = prev, j-sl.start, raw
            else:
                raise ValueError("representation")
            prev = raw
    return state


def ambiguity(data, spans, mode):
    symbol = keys(data, mode)
    hist = defaultdict(Counter)
    nbad = 0
    for sl in spans:
        seen, clash = {}, False
        for j in range(sl.start, sl.stop):
            label = int(data.y[j])
            key = symbol[j]
            hist[key][label] += 1
            clash |= seen.setdefault(key, label) != label
        nbad += int(clash)
    n = sum(sum(h.values()) for h in hist.values())
    return {"rows": n, "trials": len(spans), "patterns": len(hist),
            "minimum_misses": n-sum(max(h.values()) for h in hist.values()),
            "ambiguous": sum(len(h)>1 for h in hist.values()), "internally_inconsistent": nbad}


def path(y, pred, sl):
    equal = y[sl] == pred[sl]
    n = len(equal)
    k = int(np.cumprod(equal, dtype=np.int64).sum())
    return n, k, int(equal.sum())


def pool(values):
    n, k, h = zip(*values, strict=True)
    score = sum((F(z,s) for z,s in zip(k,n)), F())/len(n)
    return dict(first=sum(v>=1 for v in k), first_three=sum(v>=3 for v in k),
                at_least_three=sum(v>=3 for v in n), steps=sum(n), trials=len(n),
                matched_before_exit=sum(k), hits=sum(h), full=sum(s==z for s,z in zip(n,k)),
                mean_fraction=round(float(score), 9))


def effect(spans, groups, arm, bp):
    by_task = defaultdict(list)
    chart = Counter()
    full = [0, 0, 0, 0]
    for sl in spans:
        i = sl.start
        n, k, _ = arm[i]
        _, b, _ = bp[i]
        chart[k+1 if k<n else 0] += 1
        full[2*int(k==n)+int(b==n)] += 1
        by_task[int(groups[i])].append(F(k-b, n))
    means = {g:sum(v)/len(v) for g,v in by_task.items()}
    weighted = sum((sum(v) for v in by_task.values()))/len(spans)
    return {"first_miss_zero_if_full": dict(sorted(chart.items())),
            "neither_bp_arm_both": full,
            "task_gain": {g:str(v) for g,v in means.items()},
            "average_task_gain": str(sum(means.values())/len(means)),
            "average_trial_gain": str(weighted),
            "passes": (full[2]>=full[1] and weighted>=0 and (full[2]>full[1] or weighted>0))}


def evaluate(folder, dom, ref, peer):
    from compact import batch
    from optimizers import infer
    from prefix import load
    fitted = models(folder, dom, ref)
    panel = load(folder/"taudata", dom, ("score",))
    data = batch(panel, ref["columns"])
    labels = {}
    for t, g, a, ok in zip(panel.source, panel.group, panel.trial, panel.success, strict=True):
        check(labels.setdefault((t,g,a), bool(ok)) == bool(ok), "mixed outcomes")
    spans = list(data.blocks())
    check(len(spans) == len(labels) == len(set(data.group))*16, "incomplete")
    ok = [sl for sl in spans if labels[data.teacher[sl.start], data.group[sl.start], data.trial[sl.start]]]
    by_mode = {"all": spans, "successful": ok}
    paths, summaries = {}, {}
    for m, params in fitted.items():
        pred = infer(data.x, params)
        values = {s.start:path(data.y, pred, s) for s in spans}
        paths[m] = values
        result = {}
        for name, choices in by_mode.items():
            for t, source in enumerate((*SOURCE_NAMES, "pooled")):
                subset = [values[s.start] for s in choices if t==4 or t==data.teacher[s.start]]
                result.setdefault(source, {})[name] = pool(subset)
        if m in ("direct", "prior", "head_adam", "full_bp"):
            check(result == peer["sequence"][m], "independent sequence mismatch: "+m)
        summaries[m] = result
    effects, limits = {}, {}
    for name, choices in by_mode.items():
        effects[name] = {m: effect(choices, data.group, v, paths["full_bp"]) for m,v in paths.items()}
        limits[name] = {mode: ambiguity(data, choices, mode) for mode in ("compact","previous","clock","both")}
        for field, number in limits[name]["compact"].items():
            check(number == peer["ceilings"][name]["compact"][field], field)
    primary = effects["successful"]["greedy"]
    print(dom, len(ok), primary["neither_bp_arm_both"], primary["passes"], flush=True)
    return {"paths": summaries, "vs_bp": effects, "limitations": limits}


def main(folder):
    refs = verified(folder)
    p = folder/"reference_paths.json"
    check(sha(p) == SEQ_DIGEST, "reference mismatch")
    peer = json.loads(p.read_bytes())
    report = {"peer": SEQ_DIGEST}
    for dom in ("airline", "retail"):
        report[dom] = evaluate(folder, dom, refs[dom], peer[dom])
    write(folder/"paths.json", report)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
