"""All comparisons are aligned at the same decision point. Never act."""
from collections import Counter,defaultdict
from itertools import product
import json
from pathlib import Path
import sys
import numpy as np

from prefix import root
from ..score import dev_files
from ..arguments.copying import calls,inspect,norm
from ..arguments.values import predict
from .model import HERE,RULES,VALUES,prepare,predict_file,require,signed

MAIN = "guard_recent_primary"


def targets(d):
    pending = False
    for turn in d["turns"]:
        if turn["speaker"]=="USER":
            pending = True
            continue
        a = tuple(calls(turn))
        require(len(a)<=1 and (pending or not a),"unexpected teacher protocol")
        if pending:
            yield a[0] if a else None
        pending = False


def mark(counter,guess,proposed,correct,keys):
    if guess is None:
        result = "reply" if correct is None else "miss"
    else:
        complete = all(v is not None for v in proposed.values())
        counter["complete_proposals"] += int(complete)
        counter["incomplete"] += int(not complete)
        if correct is None:
            result = "extra"
            counter["complete_extra"] += int(complete)
        elif guess!=correct:
            result = "wrong_method"
        elif keys.keys()!=proposed.keys():
            result = "wrong_keys"
        elif not complete:
            result = "missing_value"
        elif proposed!=keys:
            result = "wrong_value"
        else:
            result = "full"
            counter["nonempty"] += int(bool(keys))
    counter[result] += 1
    return result in ("reply","full")


def uncertainty(rates):
    labels = ["guard_required_primary","guard_all_primary","guard_recent_literal"]
    rng = np.random.default_rng(24122689)
    n = len(rates[MAIN])
    d = np.column_stack([rates[MAIN]-rates[k] for k in labels])
    boot = np.empty((10000,len(labels)))
    for i in range(0,len(boot),100):
        boot[i:i+100] = d[rng.integers(0,n,(100,n))].mean(axis=1)
    intervals = np.quantile(boot,[.025/3,1-.025/3],axis=0)
    return {k:dict(delta=float(d[:,j].mean()),interval=intervals[:,j].tolist(),
                   passed=bool(intervals[0,j]>0)) for j,k in enumerate(labels)}


def value_oracle(h,truth,values,seen,breakdown):
    fields = truth[2]
    q = predict(h,truth[0],truth[1],[k for k,v in fields],values)
    possible = []
    yes = {v:True for v in VALUES}
    for k,target,available,_ in inspect(h,truth,values[0]):
        label = ("new_key" if k not in values[0] else "frequent" if target in values[0][k]
                 else "rare" if (k,target) in seen else "new_value")
        t = breakdown[label]
        t["fields"] += 1
        possible.append(available["dictionary"])
        for v in VALUES:
            guess = q[k][v]
            t[v+"_proposals"] += int(guess is not None)
            t[v+"_correct"] += int(guess==target)
            yes[v] &= guess==target
    return all(possible),yes


def evaluate(repo,parts,values,support,seen,cat):
    live = json.loads((HERE.parent/"selection/preserve.json").read_bytes())
    ref = json.loads((HERE.parent/"arguments/readout.json").read_bytes())
    method = json.loads((HERE.parent/"results.json").read_bytes())
    counts,full,groups = defaultdict(Counter),defaultdict(list),[]
    files,ids = {},[]
    stages,breakdown,labels = defaultdict(Counter),defaultdict(Counter),Counter()
    for file,sha,items in dev_files(repo):
        predictions,g,keys = predict_file(items,parts,values,support,cat)
        files[file] = sha
        groups.extend(g+len(ids))
        ids.extend(keys)
        actual = (y for d in items for y in targets(d))
        for (h,outputs),truth in zip(predictions,actual,strict=True):
            correct = truth[:2] if truth else None
            expected = {k:norm(v) for k,v in truth[2]} if truth else {}
            if truth:
                required,optional = cat[correct]
                labels["outside"] += int(not (required<=expected.keys()<=required|optional))
                labels["calls"] += 1
                labels["nonempty"] += int(bool(expected))
                possible,yes = value_oracle(h,truth,values,seen,breakdown)
                labels["covered"] += int(possible)
                for v in VALUES:
                    labels[v] += int(yes[v] and bool(expected))
            for route,(pred,output) in outputs.items():
                if truth and pred==correct:
                    stages[route]["method"] += 1
                    stages[route]["with_oracle_keys_and_values_in_map"] += int(possible)
                    for v in VALUES:
                        stages[route][v+"_oracle_keys"] += int(yes[v])
                for rule,v in product(RULES,VALUES):
                    k = "_".join((route,rule,v))
                    matched = mark(counts[k],pred,output[rule,v] if pred else None,correct,expected)
                    full[k].append(matched)
    signed.cache_clear()
    require(files==method["files"] and root(sorted(ids))==method["roster"],"inputs")
    require(labels["calls"]==7666 and labels["nonempty"]==7462 and labels["covered"]==7158,
            "oracle population")
    for v in VALUES:
        require(labels[v]==ref["dev"]["stats"][v]["nonempty_correct"],"value drift")
    for route,stat in stages.items():
        require(stat["method"]==live["stats"][route]["groups"]["calls"]["final"],"method drift")
    rates = {}
    size = np.bincount(groups)
    require(len(size)==2482 and (size>0).all() and size.sum()==24363,"decision count")
    for k,t in counts.items():
        require(t["extra"]==1069 and t["miss"]==2083 and
                sum(t[m] for m in ("miss","wrong_method","wrong_keys","missing_value",
                                    "wrong_value","full"))==7666,"ledger")
        rates[k] = np.bincount(groups,weights=full[k])/size
        t["macro"] = float(rates[k].mean())
        t["perfect_dialogues"] = int((rates[k]==1).sum())
        t["nonempty_recall"] = t["nonempty"]/labels["nonempty"]
        t["precision"] = t["full"]/t["complete_proposals"]
        t["step"] = (t["full"]+t["reply"])/len(groups)
    tests = uncertainty(rates)
    quality = counts[MAIN]["precision"]>=.8 and counts[MAIN]["nonempty_recall"]>=.1
    comparison = all(v["passed"] for v in tests.values())
    return dict(method=root(live),value=root(ref),breakdown=breakdown,labels=labels,stages=stages,
        stats=counts,tests=tests,quality=quality,comparison=comparison,passed=quality and comparison)


if __name__=="__main__":
    repo = Path(sys.argv[1])
    print(json.dumps(evaluate(repo,*prepare(repo)),indent=2,sort_keys=True,allow_nan=False))
