"""Ask for a current label only. Replay never changes the recorded environment."""
from fractions import Fraction as F
from pathlib import Path
import json
import sys

import numpy as np

from decision import need, oracle, select, simulate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0,str(ROOT))
from train import assignment, candidates, design, digest, load_data, sha, sources, subset, verified, write

BUDGETS = (0,1,2,4,8)


def traces(raw,columns,params):
    from compact import batch,q24
    from optimizers import infer
    p = batch(raw,columns)
    z = design(p,"lift")
    w,u,v = params
    need(np.array_equal(u,u.astype(np.int64)))
    a = z@q24(w) + np.maximum(z@u.astype(np.int64),0)@q24(v)
    local = a.argmax(axis=1)
    need(np.array_equal(local,infer(z,params)))
    gaps = np.diff(np.sort(a,axis=1)[:,-2:],axis=1).ravel()
    return [[(p.x[j].tobytes(),int(p.y[j]),int(local[j]),int(gaps[j]))
             for j in range(s.start,s.stop)] for s in p.blocks()]


def prepare(raw,n,k,record):
    columns,train,_ = subset(raw,n,k)
    _,params,_ = next(candidates(train,"lift"))
    need(record["columns"]==columns and digest(params)==record["arms"]["lift"]["digest"])
    phase = assignment(n,k)[raw.group]
    dev = raw.subset((phase==1)&(raw.source<3)&raw.success)
    examples = traces(dev,columns,params)
    lock = {}
    for b in BUDGETS:
        gap = select(examples,b)
        meter,_ = simulate(examples,"gap",b,gap)
        lock[str(b)] = dict(threshold=gap,dev=meter)
    return dict(choices=lock,trials=len(examples)),params


def evaluate(trials,selection,baseline,limit):
    index = baseline["arms"].index("lift")
    lengths = baseline["trials"]
    need(len(lengths)==len(trials))
    old,offset = simulate(trials,"none",0)
    need(offset==[r[4+index] for r in lengths])
    fixed = oracle(trials,max(BUDGETS),False)
    free = oracle(trials,max(BUDGETS),True)
    need(fixed[0][0]==old["matched"] and free[0][0]==limit)
    rows = {}
    for b in BUDGETS:
        perfect = sum(sum(p!=y for x,y,p,m in trial)<=b for trial in trials)
        need(fixed[b][0]<=min(free[b][0],perfect))
        measures = {}
        for name in ("early","after","gap"):
            gap = selection["choices"][str(b)]["threshold"]
            row,prefix = simulate(trials,name,b,gap)
            need(all(z<=v for z,v in zip(offset,prefix,strict=True)))
            need(old["matched"]<=row["matched"]<=fixed[b][0])
            extra = row["matched"]-old["matched"]
            row.update(gain=extra,price=str(F(extra,row["paid"])) if row["paid"] else None)
            measures[name] = row
        rows[str(b)] = dict(fixed=fixed[b],free=free[b],perfect=perfect,policies=measures)
    return dict(trials=len(trials),steps=sum(map(len,trials)),old=old,rows=rows)


def main(mode,root):
    verified(root)
    from prefix import DOMAINS
    spec = json.loads((ROOT/"folds.json").read_bytes())
    need(spec["files"]==sources())
    first = {"sources":{p:sha(HERE/p) for p in ("PLAN.md","decision.py","study.py",
             "test_decision.py","../../folds.json","../../folds_eval.json","../ceilings.json")}}
    table = {}
    for dom in DOMAINS:
        raw,n,_ = load_data(root,dom)
        table[dom] = (raw,n,[])
        first[dom] = []
        for k in range(5):
            choice,params = prepare(raw,n,k,spec[dom][k])
            first[dom].append(choice)
            table[dom][2].append(params)
        print(dom,"selected",flush=True)
    if mode=="train":
        write(root/"questions.json",first)
        return
    need(mode=="evaluate" and first==json.loads((HERE/"questions.json").read_bytes()))
    ceiling = json.loads((HERE.parent/"ceilings.json").read_bytes())
    base = json.loads((ROOT/"folds_eval.json").read_bytes())
    result = {"selection":sha(HERE/"questions.json")}
    for dom,(raw,n,params) in table.items():
        result[dom] = []
        for k,p in enumerate(params):
            data = raw.subset((assignment(n,k)[raw.group]==2)&raw.success)
            trials = traces(data,spec[dom][k]["columns"],p)
            previous = dict(arms=base["arms"],trials=base[dom]["parts"][k]["success"])
            report = evaluate(trials,first[dom][k],previous,ceiling[dom][k]["history"]["trie"])
            result[dom].append(report)
        print(dom,"scored",flush=True)
    write(root/"questions_eval.json",result)


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]).resolve())
