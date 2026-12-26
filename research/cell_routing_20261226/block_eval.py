"""Paired final sender interventions. Train on 29 accounts then add the thirtieth."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as tick

import numpy as np

from block_edit import ALL, Local, adam, edit, expand, improvement, table
from compact import RIDGE, q24
from pointer_eval import frozen
from prefix import HERE, require
from retail_pointer import reference, split, train_data
from scale import counts, evaluations, score_batch

METHODS = (1, 2, 4, "diagonal", "full", "adam128")
STEPS = (1,2,4,8,16,32,64,128)


def version(key):
    return "blocks"+str(key) if type(key) is int else key


def apply(local, h, b, mode):
    if mode == "adam128":
        for _, values in adam(h,b,local.w):
            pass
        groups = ALL
    else:
        groups, values = edit(h,b,local.w,mode)
    patch = local.propose(groups, values)
    local.apply(patch)
    return groups, len(patch.payload)


def checked(h, b, profile, parent):
    out = {"parent":parent}
    sizes = {}
    for mode in METHODS:
        local = Local(1,profile,parent)
        groups, size = apply(local,h,b,mode)
        require(np.array_equal(local.cache,table(local.w)), "refreshed table")
        out[version(mode)] = local.w
        sizes[version(mode)] = size
        previous = parent[expand(groups)]
        local.apply(local.propose(groups,previous))
        require(local.epoch == 3 and np.array_equal(local.w,parent) and
                np.array_equal(local.cache,table(parent)), "restored parent coordinates")
    for step, u in adam(h,b,parent):
        if step == 128:
            require(np.array_equal(u,out["adam128"]), "adam")
        out[f"adam{step}"] = u
    return out, sizes


def evaluate(active, held, trained, test, fitted):
    locals_, _ = counts(active,trained)
    total = locals_.sum(axis=0)
    examples = []
    metrics = {}
    dimensions = []
    setup = 0
    for sender, piece in enumerate(locals_):
        old = total-piece
        prior = q24(np.linalg.solve(old[:64,:64]+RIDGE*np.eye(64),old[:64,-1]))
        start = tick()
        combined = old+piece
        h = combined[:64,:64]+RIDGE*np.eye(64)
        b = combined[:64,-1]
        setup += tick()-start
        profile = sha256(b"binary-visible-rank-int-v1"+old.tobytes()).digest()
        models, sizes = checked(h,b,profile,prior)
        require(np.array_equal(models["full"],fitted["rank30"][:64,0]), "locked full")
        examples.append((h,b,profile,prior,models))
        dimensions.append([sum(bool(np.any(group)) for group in
                               (models["full"]-prior).reshape(16,4)),
                           int(np.count_nonzero(models["full"]-prior))])
        names = list(models)
        w = np.column_stack([np.stack(list(models.values())),np.zeros(len(models),np.int64)])
        scores = score_batch(held,test,w)
        base = scores[0]
        for name, s in zip(names,scores,strict=True):
            row = metrics.setdefault(name,dict(drops=[],hits=[],complete=[],change_by_sender=[],
                                               payload=sizes.get(name,258 if name != "parent" else 0)))
            row["drops"].append(improvement(h,b,prior,models[name]))
            row["hits"].append(int(s[:6].sum()))
            row["complete"].append(int(s[6:].sum()))
            row["change_by_sender"].append(int(s[:6].sum()-base[:6].sum()))
        require(sender < 30, "sender")
    return examples, metrics, dimensions, setup


def timed(examples):
    samples = {version(m):[] for m in METHODS}
    for round_id in range(-1,5):
        for shift in range(len(METHODS)):
            m = METHODS[(shift+round_id)%len(METHODS)]
            states = [Local(1,p,w) for _,_,p,w,_ in examples]
            start = tick()
            for state,(h,b,_,_,_) in zip(states,examples,strict=True):
                apply(state,h,b,m)
            elapsed = tick()-start
            for state,(_,_,_,_,models) in zip(states,examples,strict=True):
                require(np.array_equal(state.w,models[version(m)]), "timed edit")
            if round_id >= 0:
                samples[version(m)].append(elapsed)
    return {k:dict(samples_ns=v,median_ns=median(v)) for k,v in samples.items()}


def report(folds):
    out = {}
    total = sum(sum(f["full"]["drops"]) for f in folds)
    require(total > 0, "gain denominator")
    for name in folds[0]:
        rows = [f[name] for f in folds]
        gain = sum(sum(r["drops"]) for r in rows)
        delta = [s for r in rows for s in r["change_by_sender"]]
        out[name] = dict(gain_numerator=gain, fraction=str(F(gain,total)),
                         losses=sum(s<0 for s in delta), wins=sum(s>0 for s in delta),
                         hits=sum(sum(r["hits"]) for r in rows),
                         complete=sum(sum(r["complete"]) for r in rows), payload=rows[0]["payload"])
    require(out["full"]["hits"] == 192*30 and out["full"]["complete"] == 139*30, "evaluation")
    return out


def main(tau, retail, folder):
    orders, _, owners, goals = reference(retail)
    trained = train_data(tau,orders,owners)
    test = evaluations(tau,orders,owners,goals)
    fitted = frozen(folder)
    folds, runs, changes = [], [], []
    setup = 0
    for i in range(6):
        active, held = split(owners,i)
        examples, metrics, dim, elapsed = evaluate(active,held,trained,test,fitted[i])
        folds.append(metrics)
        changes.extend(dim)
        setup += elapsed
        runs.extend(examples)
    result = report(folds)
    timing = timed(runs)
    check = result["blocks2"]
    passed = (F(check["fraction"]) >= F(9,10) and
              check["hits"] >= max(result[k]["hits"] for k in ("parent","full")) and
              timing["blocks2"]["median_ns"] < timing["full"]["median_ns"])
    files = ("block_edit.py","block_eval.py","pointer_lock.json","scale.py","PATCH_PLAN.md")
    info = dict(methods=result, timing=timing, setup_ns=setup, count=len(runs),
                full_changed_blocks=Counter(s for s,_ in changes),
                full_changed_coordinates=Counter(s for _,s in changes),
                task_comparisons=30*284, predeclared_pass=passed,
                code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in files},
                fold_deltas=[{k:v["change_by_sender"] for k,v in f.items()} for f in folds])
    print(json.dumps(info,sort_keys=True,separators=(",",":")))


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:]))
