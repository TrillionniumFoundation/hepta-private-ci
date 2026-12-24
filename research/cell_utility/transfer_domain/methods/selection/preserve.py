"""Prioritize the unseen set without conditioning on the true action."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from prefix import Q,root
from ...score import decide
from ..score import choose,dev_files,summary
from .score import strata
from .fit import COLUMNS,HERE,fit,views,require,signed


def guard(base,alternative,known):
    require(base.shape==alternative.shape and len(known)==base.shape[1] and
            known.dtype==bool and np.isfinite(base).all() and
            np.isfinite(alternative).all(),"gate domain")
    p = choose(base)
    if not known.any():
        return p
    local = choose(alternative[:,known])
    q = np.flatnonzero(known)[np.maximum(0,local)]
    update = (p>=0)&known[np.maximum(0,p)]&(local>=0)
    return np.where(update,q,p)


def provider(p,prior,dev,*,reject):
    options = defaultdict(dict)
    for i,(s,m) in enumerate(dev):
        require(s not in options[m],"duplicate pair")
        options[m][s] = i
    out = p.copy()
    for i,(k,a) in enumerate(zip(p,prior,strict=True)):
        if k<0:
            continue
        candidates = options[dev[k][1]]
        if reject and len(candidates)>1:
            out[i] = -2
        elif a is not None and a[0] in candidates:
            out[i] = candidates[a[0]]
    return out


def intervals(rates):
    target = rates["guard"]
    labels = ("transition_C","original_C")
    d = np.column_stack([target-rates[k] for k in labels])
    rng = np.random.default_rng(24122686)
    boot = np.empty((10000,2))
    for i in range(0,len(boot),100):
        boot[i:i+100] = d[rng.integers(0,len(d),(100,len(d)))].mean(axis=1)
    limits = np.quantile(boot,[.0125,.9875],axis=0)
    return {k:dict(delta=float(d[:,j].mean()),interval=limits[:,j].tolist(),
                   passed=bool(limits[0,j]>0)) for j,k in enumerate(labels)}


def transitions(a,b,y,call,kind,dev):
    options = np.asarray([a[1] for a in dev])
    def count(mask):
        lost = mask&(a==y)&(b!=y)
        won = mask&(b==y)&(a!=y)
        return dict(n=int(mask.sum()),changed=int((mask&(a!=b)).sum()),gain=int(won.sum()),
                    loss=int(lost.sum()),gated_gain=int((won&(call==1)).sum()),
                    gated_loss=int((lost&(call==1)).sum()))
    valid = y>=0
    return dict(calls=count(valid),exact=count(kind==1),renamed=count(kind==2),
        novel=count(kind==3),methods=[count(valid&(options[np.maximum(0,y)]==k))
                                    for k in sorted(set(options))])


def compare(repo,training,parts):
    reference = json.loads((HERE/"results.json").read_bytes())
    require(reference["training"]==root(training),"model drift")
    train,dev,table,gate,heads = parts
    methods = {a[1] for a in train}
    known = np.array([k in methods for _,k in dev])
    known_out = lambda p:(p>=0)&~known[np.maximum(0,p)]
    lock = json.loads((HERE.parent/"results.json").read_bytes())
    inputs,ids,columns = {},[],defaultdict(list)
    for file,sha,items in dev_files(repo):
        inputs[file] = sha
        x,s,y,actions,prev,groups,keys = views(items)
        a = s[:,COLUMNS["transition"]]@heads["transition"]/Q
        b = s[:,COLUMNS["original"]]@heads["original"]/Q
        base,other = a@table["C"],a@table["CM"]
        p = guard(base,other,known)
        columns["transition_C"].append(choose(base))
        columns["original_C"].append(choose(b@table["C"]))
        columns["transition_CM"].append(choose(other))
        columns["guard"].append(p)
        columns["previous"].append(provider(p,prev,dev,reject=False))
        columns["abstain"].append(provider(p,prev,dev,reject=True))
        columns["truth"].append(np.array([-1 if t is None else dev.index(t) for t in actions]))
        columns["call"].append(decide(x@gate))
        columns["stage"].append(np.array([0 if c is None else 1 if t and c[0]==t[0] else 2
                                          for t,c in zip(actions,prev)]))
        columns["kind"].append(np.array([0 if t is None else 1 if t in train else
                                         2 if t[1] in methods else 3 for t in actions]))
        columns["group"].append(groups+len(ids))
        ids.extend(keys)
    signed.cache_clear()
    require(inputs==lock["files"] and root(sorted(ids))==lock["roster"],"dev")
    data = {k:np.concatenate(v) for k,v in columns.items()}
    y,c,t,h,g = [data.pop(k) for k in ("truth","call","stage","kind","group")]
    info,drift,rates,sections = {},{},{},{}
    for k,p in data.items():
        info[k],rates[k] = summary(y,p,c,g,t==0,h)
        sections[k] = strata(p,y,c,dev,t)
        if k in reference["stats"]:
            require(info[k]==reference["stats"][k],"rerun "+k)
        source = "guard" if k in ("previous","abstain") else "transition_C"
        drift[k] = transitions(data[source],p,y,c,h,dev)
    tests = intervals(rates)
    original,result = data["transition_C"],data["guard"]
    require(np.array_equal(np.where(known_out(original),original,-1),
                           np.where(known_out(result),result,-1)),"novel proposals changed")
    change = drift["guard"]["calls"]
    net = change["gated_gain"]-change["gated_loss"]
    return dict(reference=root(reference),stats=info,strata=sections,comparisons=drift,tests=tests,
        unseen_proposals=int(known_out(result).sum()),unseen_in_calls=int((known_out(result)&(c==1)).sum()),
        unseen_correct_lost=drift["guard"]["novel"]["loss"],net=net,
        passed=net>=100 and all(v["passed"] for v in tests.values()))


if __name__=="__main__":
    path = Path(sys.argv[1])
    print(json.dumps(compare(path,*fit(path)),sort_keys=True,indent=2,allow_nan=False))
