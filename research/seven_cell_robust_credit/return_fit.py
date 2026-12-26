"""Estimate a forced-call reward using only component-held-out proposals for the main head."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
import numpy as np
import sklearn

from context_cases import assign,old,tasks
from division_fit import HALF,MODELS,SEEDS
from division_predict import conditional
from division_wide import N
from gram_forecast import infer
from sense_prepare import HERE,check,digest,dump,pin,put
from set_value_fit import descend,export,inputs
from set_value_math import D,Q,parts
from set_value_native import Native
from set_value_score import actual

PLAN = "ecc3732454ddc080f514d6265d9527554430768ba889befad789bdb49f7a8365"
GROUPS = 4
BATCH = HALF//GROUPS
NAMES = tuple(f"{seed}_{family}" for seed in SEEDS for family in MODELS)


def folds(root):
    # The frozen component partition consumes only questions, never live answers.
    old_rows,_,_ = old(root)
    prompts,_ = tasks(root)
    group,parts = assign(old_rows,prompts)
    history = json.loads((HERE/"context_inputs.json").read_bytes())
    a = json.loads((HERE/"set_value_input_A.json").read_bytes())
    ids = parts["X"]
    check(pin(dump(group))==history["components"] and pin(dump(parts))==history["split"]
          and pin(dump(ids))==a["order"],"component map")
    blocks = defaultdict(list)
    for i,k in enumerate(ids):
        blocks[group[k]].append(i)
    check(len(blocks)==83 and len(ids)==380,"A components")
    which = [-1]*len(ids)
    size = [0]*4
    for indices in sorted(blocks.values(),key=lambda b:(-len(b),ids[b[0]])):
        j = min(range(4),key=size.__getitem__)
        size[j] += len(indices)
        for i in indices:
            which[i] = j
    check(set(which)==set(range(4)) and all(len({which[i] for i in b})==1 for b in blocks.values()),
          "whole components")
    return which


def train(trees,method,seed,x,y):
    model = MODELS[method](n_estimators=trees,max_depth=9,min_samples_leaf=4,max_features=0.7,
                           bootstrap=False,n_jobs=1,random_state=seed)
    model.fit(x,np.asarray(y))
    forest = [export(t,x) for t in model.estimators_]
    routes = model.apply(x)
    for i,row in enumerate(x.tolist()):
        check([descend(t,row) for t in forest]==routes[i].tolist(),"exported leaf")
    return forest


def tables(forest,values):
    result = []
    for tree in forest:
        table = {}
        for leaf,items in tree["leaves"].items():
            per,rem = divmod(Q,len(items))
            counts = Counter()
            for j,i in enumerate(items):
                counts[values[i]] += per+int(j<rem)
            check(sum(counts.values())==Q,"leaf weights")
            table[int(leaf)] = counts
        result.append((tree["steps"],table))
    return result


def proposer(forest,row,width,native,counts):
    check(len(forest) in (BATCH,HALF),"number of trees")
    raw,branches = infer(forest,row)
    law = {k:v*(HALF//len(forest)) for k,v in raw.items()}
    check(sum(law.values())==N and 0 not in law,"forced call")
    action,value,den = conditional(law,width,native,counts)
    counts["branches"] += branches
    counts["queries"] += len(forest)
    counts["checked_actions"] += (1<<width)-1
    if not width:
        check(not action and not value,"no tools")
    else:
        optimum = min((-sum((2*D*(z&y).bit_count()*p)//(z.bit_count()+y.bit_count())
                             for y,p in law.items()),z.bit_count(),parts(z),z) for z in range(1,1<<width))
        check(optimum[-1]==action and 2*(-optimum[0])==value and den==2*D*N,"best nonempty")
    return action,value,den


def fit(seed,method,packet,x,fold,api,out):
    labels = packet["labels"]
    saved,models = [],[]
    for t in range(GROUPS):
        ids = [i for i,y in enumerate(labels) if y and fold[i]!=t]
        y = [labels[i] for i in ids]
        target = [[0]+[(z>>b)&1 for b in range(12)] for z in y]
        forest = train(BATCH,method,seed+10000+1000*t,x[ids],target)
        check(all(fold[i]!=t for i in ids),"component exclusion")
        models.append(tables(forest,y))
        saved.append(dict(forest=forest,labels=y))
    all_trees = [tree for group in models for tree in group]
    check(len(all_trees)==HALF and sum(len(g["labels"]) for g in saved)==3*261,"support")
    scores = {}
    traces = {}
    summary = {}
    for k in ("D","D1"):
        trace = []
        counts = Counter()
        for i,(row,votes) in enumerate(packet["inputs"]):
            width = sum(v>=0 for v in votes)
            check(0<width<=12 and labels[i]<(1<<width),"A directory")
            selected = models[fold[i]] if k=="D" else all_trees
            z,_,_ = proposer(selected,row,width,api,counts)
            gain = actual(z,labels[i])-actual(0,labels[i])
            trace.append([z,gain])
        targets = [g for _,g in trace]
        scores[k] = targets
        traces[k] = trace
        summary[k] = dict(counts=counts,ordered=pin(dump(trace)),total=sum(targets),
                          positive=sum(g>0 for g in targets),negative=sum(g<0 for g in targets))
    item = {"members":saved}
    for k,targets in scores.items():
        item[k] = dict(forest=train(HALF,method,seed,x,targets),labels=targets)
    key = f"{seed}_{method}"
    payload = dump(item)
    put(out/key,payload)
    return dict(model=pin(payload),bytes=len(payload),head=summary,
                arm_bytes={k:len(dump(item[k])) for k in item},
                nodes={k:sum(len(t["steps"]) for g in (p if k=="members" else [p])
                             for t in g["forest"]) for k,p in item.items()},
                different_advice=sum(u[0]!=v[0] for u,v in zip(*traces.values(),strict=True)),
                different_target=sum(u!=v for u,v in zip(*scores.values(),strict=True)))


def run(root,a,lib,out):
    check(digest(HERE/"RETURN_PLAN.md")==PLAN and (sklearn.__version__,np.__version__)==("1.8.0","2.3.5"),
          "training contract")
    packet,x = inputs(a,"A")
    which = folds(root)
    out.mkdir(mode=0o700)
    api = Native(lib)
    try:
        records = {f"{s}_{m}":fit(s,m,packet,x,which,api,out) for s in SEEDS for m in MODELS}
    finally:
        api.close()
    check(list(records)==list(NAMES),"paired panel")
    return dict(plan=PLAN,source=digest(Path(__file__)),a=digest(a),counts=api.calls,
                folds=pin(dump(which)),sizes=[which.count(i) for i in range(4)],
                positive=[sum(v>0 and t==i for v,t in zip(packet["labels"],which,strict=True))
                          for i in range(4)],fits=records)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
