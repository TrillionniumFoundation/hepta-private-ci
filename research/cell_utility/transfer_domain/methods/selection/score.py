"""Assess fixed-gate ranking with provider and method separated."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

import numpy as np
from prefix import Q,root
from ...score import decide
from ..score import summary,choose,dev_files
from .fit import HERE,COLUMNS,fit,views,require,signed


def conflict(cache,x,label):
    x = x.copy()
    x.eliminate_zeros()
    x.sort_indices()
    for i,k in enumerate(label):
        s = slice(x.indptr[i],x.indptr[i+1])
        key = (x.indices[s].tobytes(),x.data[s].tobytes())
        cache[key][int(k)] += 1


def floor(cache):
    return dict(distinct=len(cache),conflicts=sum(len(t)>1 for t in cache.values()),
                minimum_wrong=sum(sum(t.values())-max(t.values()) for t in cache.values()))


def assess(s,w,table):
    rows = {k:s[:,cols]@w[k]/Q for k,cols in COLUMNS.items()}
    rows["mean"] = (rows["original"]+rows["transition"])/2
    preds = {}
    for model,values in rows.items():
        for rule,c in table.items():
            if model=="mean" and rule=="M":
                continue
            preds[model+"_"+rule] = choose(values@c)
    return preds


def strata(pred,y,call,dev,stage):
    names = np.asarray([name for provider,name in dev])
    counts = Counter(names)
    valid = y>=0
    tied_name = np.array([False if i<0 else counts[names[i]]>1 for i in y])
    ok = pred==y
    name_ok = (pred>=0)&(names[np.maximum(0,pred)]==names[np.maximum(0,y)])
    rows = dict(all=valid,first=stage==0,later=stage!=0,repeat=stage==1,
                switch=stage==2,collision=tied_name)
    detail = {}
    for k,v in rows.items():
        mask = v&valid
        detail[k] = dict(n=int(mask.sum()),ranked=int((mask&ok).sum()),
            method_only=int((mask&name_ok).sum()),final=int((mask&ok&(call==1)).sum()),
            wrong_provider=int((mask&name_ok&~ok).sum()))
    return detail


def comparison(values):
    target = values["mean_CM"]
    n = len(target)
    names = ["original_C","transition_C"]
    diffs = np.column_stack([target-values[k] for k in names])
    rng = np.random.default_rng(24122685)
    scores = np.empty((10000,2))
    for j in range(0,len(scores),100):
        ix = rng.integers(0,n,(100,n))
        scores[j:j+100] = diffs[ix].mean(axis=1)
    intervals = np.quantile(scores,[.0125,.9875],axis=0)
    return {k:dict(delta=float(diffs[:,i].mean()),interval=intervals[:,i].tolist(),
                   passed=bool(intervals[0,i]>0)) for i,k in enumerate(names)}


def evaluate(repo,train,dev,table,gate,heads):
    old = json.loads((HERE.parent/"results.json").read_bytes())
    gate_lock = json.loads((HERE.parent/"context/results.json").read_bytes())
    names = {p[1] for p in train}
    cache = {k:defaultdict(Counter) for k in COLUMNS}
    cache["mean"] = defaultdict(Counter)
    fields = defaultdict(list)
    choices = defaultdict(list)
    files,all_ids = {},[]
    for filename,sha,items in dev_files(repo):
        files[filename] = sha
        x,s,y,actions,prev,group,ids = views(items)
        truth = np.array([-1 if a is None else dev.index(a) for a in actions])
        mask = truth>=0
        require(np.array_equal(mask,y),"call mask")
        stage = np.array([0 if p is None else 1 if a and a[0]==p[0] else 2
                          for p,a in zip(prev,actions)])
        kind = np.array([0 if a is None else 1 if a in train else 2 if a[1] in names else 3
                         for a in actions])
        for k,cols in COLUMNS.items():
            conflict(cache[k],s[mask][:,cols],truth[mask])
        joint = np.union1d(COLUMNS["original"],COLUMNS["transition"])
        conflict(cache["mean"],s[mask][:,joint],truth[mask])
        for k,v in assess(s,heads,table).items():
            choices[k].append(v)
        fields["gate"].append(decide(x@gate))
        fields["truth"].append(truth)
        fields["stage"].append(stage)
        fields["kind"].append(kind)
        fields["group"].append(group+len(all_ids))
        all_ids.extend(ids)
    signed.cache_clear()
    require(files==old["files"] and root(sorted(all_ids))==old["roster"],"roster")
    gate,y,stage,kind,g = [np.concatenate(fields[k]) for k in ("gate","truth","stage","kind","group")]
    stats,means,diagnostics = {},{},{}
    for k,v in choices.items():
        pred = np.concatenate(v)
        stats[k],means[k] = summary(y,pred,gate,g,stage==0,kind)
        diagnostics[k] = strata(pred,y,gate,dev,stage)
    require(stats["original_C"]==gate_lock["dev"]["projected"]["cross"],"control drift")
    comparisons = comparison(means)
    a,b = [stats[k] for k in ("mean_CM","original_C")]
    same = ("missed","false_positive","binary_tie")
    def wrong(record):
        return record["errors"]["wrong_method"]+record["errors"]["method_tie"]
    def new(record):
        v = record["groups"]["new_method"]
        require(v["n"]==214,"new population")
        return v["ranked"]
    criteria = dict(bootstrap=all(v["passed"] for v in comparisons.values()),
        same_timing=all(a["errors"][k]==b["errors"][k] for k in same),
        fewer_wrong=wrong(a)<wrong(b),new_method=100*(new(a)-new(b))>=-5*214)
    return dict(stats=stats,strata=diagnostics,tests=comparisons,criteria=criteria,
                lower_bounds={k:floor(v) for k,v in cache.items()},passed=all(criteria.values()))


if __name__=="__main__":
    path = Path(sys.argv[1])
    training,models = fit(path)
    require(training==json.loads((HERE/"frozen.json").read_bytes()),"train record")
    result = evaluate(path,*models)
    print(json.dumps(dict(result,training=root(training)),indent=2,sort_keys=True,allow_nan=False))
