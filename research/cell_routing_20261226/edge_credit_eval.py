"""Evaluate frozen edge budgets and order dependence. All teacher counts have a first-error proof."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from action_edge import ALL,NAMES,control,live,recover
from action_edge_eval import frozen
from choice_compare import test_tape
from edge_credit import SEED,allow,permit,run_live,streams,sweep,teacher
from edge_credit_fit import LOCK,save_streams
from method_data import NONE,sha
from method_eval import paired
from method_stage import sources
from prefix import HERE,require

PIN = "4246af8339141305aa5725c442c726bd099fac33a23e15e18f87c6b1bd6957b2"


def settings():
    raw = (HERE/"edge_credit_fit.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"frozen policy")
    f = json.loads(raw)
    require(f["source"]==sources(LOCK),"versions")
    return f


def truth(d,c,use,active):
    y = np.where(c.gate,np.where(use,active,c.baseline),NONE)
    return np.bincount(d.group[y!=d.label],minlength=int(d.group.max())+1)==0


def measure(d,c,head,used,logged):
    a = run_live(d,c,head,used)
    ok = a==d.label
    call = d.label!=NONE
    error = call&c.gate&~ok
    n = int(d.group.max())+1
    counts = lambda t:np.bincount(d.group[t],minlength=n)
    perfect = counts(~ok)==0
    require(np.array_equal(perfect,truth(d,c,used,logged)),"first error")
    first = np.full(n,len(a),int)
    np.minimum.at(first,d.group[~ok],np.flatnonzero(~ok))
    where = first[first<len(a)]
    agg = np.stack([counts(k) for k in (~call,call,~call&ok,call&ok)]+[perfect.astype(int)],axis=1)
    sums = agg.sum(axis=0)
    return dict(requests=int(used.sum()),disagree=int((used&(a!=c.baseline)).sum()),
                perfect=int(sums[4]),wrong=int(error.sum()),exact=int(sums[3]),total=int(ok.sum()),
                fp=int((~call&c.gate).sum()),fn=int((call&~c.gate).sum()),
                first_wrong=int(error[where].sum()),balanced=float((sums[2]/sums[0]+sums[3]/sums[1])/2),
                actions=sha(a.astype("<i4")),read=sha(used)),agg


def shuffle(d,c,decisions,policies,heads):
    rng = np.random.default_rng(SEED)
    groups = d.group
    lanes = streams(groups,c)
    buckets = [np.unique(groups[ix]) for ix in lanes]
    keys = sorted({m for row in policies.values() for m in row.values() if m})
    cases = {str(m):[] for m in keys}
    data = {name:{k:[] for k,v in row.items() if v} for name,row in policies.items()}
    for repeat in range(64):
        order = np.empty(int(groups.max())+1,int)
        for labels in buckets:
            order[labels] = rng.permutation(len(labels))
        indices = [ix[np.argsort(order[groups[ix]],kind="stable")] for ix in lanes]
        grants = {}
        for m in keys:
            use = np.zeros(len(groups),bool)
            for ix in indices:
                raw = permit(c.key[ix],m)
                y = np.frombuffer(raw[1:],np.uint8)
                require(np.all(3*np.cumsum(y)<=np.arange(1,len(y)+1)),"permuted budget")
                use[ix] = y
            grants[m] = use
            cases[str(m)].append(int(use.sum()))
        for name,row in policies.items():
            for key,m in row.items():
                if not m:
                    continue
                good = truth(d,c,grants[m],decisions[name])
                if not repeat:
                    v,counts = measure(d,c,heads[name],grants[m],decisions[name])
                    require(v["perfect"]==good.sum() and np.array_equal(counts[:,-1],good),"permutation")
                data[name][key].append(int(good.sum()))
    return dict(reads=cases,perfect=data)


def evaluate(work,root,folder,out,reverse):
    fit = settings()
    old = frozen()
    reference = json.loads((HERE/"action_edge_eval.json").read_text())
    w,heads = recover(work)
    d,gate = test_tape(root,folder)
    c = control(d.base,d.group,d.depth,d.catalog,gate,w,old["threshold"])
    require(sha(c.weight)==reference["bucket"] and sha(gate)==reference["gate"],"inputs")
    active = teacher(d,c,heads)
    reads,quality = sweep(d.group,d.label,c,active)
    arms,config,comparison = {},{},{}
    for name in NAMES[::-1] if reverse else NAMES:
        ref = fit["results"][name]
        prior = ref["prior"]["mask"]
        policies = dict(closed=0,prior=prior,selected=ref["selected"],open=ALL)
        config[name] = policies
        values,agg = {},{}
        for key,mask in policies.items():
            use,state = allow(c,d.group,mask)
            v,agg[key] = measure(d,c,heads[name],use,active[name])
            require(v["perfect"]==quality[name][mask] and v["requests"]==reads[mask],"replay")
            values[key] = dict(v,balance=state)
        _,uncapped = live(d.base,d.group,c,heads[name],prior)
        v,agg["unlimited"] = measure(d,c,heads[name],uncapped,active[name])
        old_result = reference["arms"][name]["results"][str(prior)]
        require(v["actions"]==old_result["action_digest"] and v["read"]==old_result["read_digest"],
                "earlier replay")
        values["unlimited"] = v
        for a,b in (("prior","unlimited"),("selected","prior"),("selected","closed"),("selected","open")):
            comparison[f"{name}/{a} minus {b}"] = paired(agg[a],agg[b],SEED)
        q = quality[name]
        arms[name] = dict(policies=values,ceiling=int(q.max()),best_count=int((q==q.max()).sum()),
                          better=int((q>q[ref["selected"]]).sum()),uniform=str(F(int(q.sum()),len(q))),
                          histogram_digest=sha(q))
    perf = shuffle(d,c,active,config,heads)
    return dict(pin=PIN,arms=arms,masks=config,paired=comparison,reordered=perf,
                cost=dict(eligible=int(c.eligible.sum()),max=int(reads.max()),
                          mean=str(F(int(reads.sum()),len(reads))),digest=sha(reads)),
                source=sources(("edge_credit_eval.py","choice_compare.py")),
                streams=save_streams(out,"test",d.group,c))


if __name__=="__main__":
    print(json.dumps(evaluate(*(Path(p) for p in sys.argv[1:5]),bool(int(sys.argv[5]))),
                     indent=2,sort_keys=True))
