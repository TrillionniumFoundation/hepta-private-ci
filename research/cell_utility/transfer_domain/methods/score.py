"""Causal ranking on the full declared dev catalogue. No parameter prediction."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

from ..dialogue import events
from ..score import decide
from .model import HERE,DEV,learn,decisions,require,root


def dev_files(repo):
    obj = events.REV+":dev"
    require(events.git(repo,"rev-parse",obj).decode().strip()==DEV,"dev identity")
    entries = events.git(repo,"ls-tree",obj).decode().splitlines()
    names = [(p,oid) for _,_,oid,p in map(str.split,entries) if p!="schema.json"]
    require([k for k,_ in names]==[f"dialogues_{i:03d}.json" for i in range(1,21)],"dev files")
    for filename,oid in names:
        blob = events.git(repo,"cat-file","blob",oid)
        require(hashlib.sha1(b"blob %d\0"%len(blob)+blob).hexdigest()==oid,"dialogue content")
        yield filename,hashlib.sha256(blob).hexdigest(),json.loads(blob)


def choose(z):
    maximum = z.max(axis=1)
    tie = (z==maximum[:,None]).sum(axis=1)!=1
    return np.where(tie,-2,z.argmax(axis=1))


def summary(truth,pred,call,groups,first,kind):
    actual = truth>=0
    selected = np.where(call==0,-1,np.where(call==1,pred,-2))
    ok = selected==truth
    counts = np.bincount(groups)
    require((counts>0).all(),"empty dialogue")
    rates = np.bincount(groups,weights=ok)/counts
    classes = dict(calls=actual,first=actual&first,known=kind==1,other_service=kind==2,
                   new_method=kind==3)
    stats = {}
    for name,mask in classes.items():
        stats[name] = dict(n=int(mask.sum()),ranked=int((mask&(pred==truth)).sum()),
            final=int((mask&ok).sum()),ties=int((mask&(pred==-2)).sum()))
    fail = dict(missed=int((actual&(call==0)).sum()),
        false_positive=int((~actual&(call==1)).sum()),binary_tie=int((call<0).sum()),
        wrong_method=int((actual&(call==1)&(pred>=0)&~ok).sum()),
        method_tie=int((actual&(call==1)&(pred==-2)).sum()))
    require(sum(fail.values())+ok.sum()==len(ok),"missing case")
    return dict(hit=float(rates.mean()),step_hit=float(ok.mean()),groups=stats,errors=fail),rates


def contrast(values):
    n = len(values["combined"])
    rng = np.random.default_rng(24122683)
    keys = ["direct","history"]
    d = np.stack([values["combined"]-values[k] for k in keys],axis=1)
    means = np.empty((10000,2))
    for i in range(0,len(means),100):
        draws = rng.integers(0,n,(100,n))
        means[i:i+100] = d[draws].mean(axis=1)
    qs = np.quantile(means,[.0125,.025,.975,.9875],axis=0)
    return {k:dict(delta=float(d[:,i].mean()),ci=qs[1:3,i].tolist(),
            adjusted=qs[[0,3],i].tolist(),passed=bool(qs[0,i]>0)) for i,k in enumerate(keys)}


def evaluate(repo,model,prior):
    history_test = {events.root([events.tokens(t["utterance"]) for t in dialogue["turns"]
                    if t["speaker"]=="USER"]) for _,_,items in events.data(repo,"test")
                    for dialogue in items}
    methods = {pair[1] for pair in model.original}
    files,rows,groups,history,ids = {},[],[],[],[]
    support = np.zeros(len(model.available),dtype=int)
    for name,content,dialogs in dev_files(repo):
        files[name] = content
        batch,_,keys,signatures,info = events.batches(dialogs)
        require(info["empty"]==info["skipped"]==0,"unscored dialogues")
        current = [s for item in dialogs for s in decisions(item)]
        text,view,first,actions = zip(*current)
        require(len(actions)==len(batch.group),"decision alignment")
        label = np.array([-1 if a is None else model.available.index(a) for a in actions])
        require(np.array_equal(label>=0,batch.answers[:,1].astype(bool)),"action alignment")
        support += np.bincount(label[label>=0],minlength=len(support))
        kind = np.array([0 if a is None else 1 if a in model.original else
                         2 if a[1] in methods else 3 for a in actions])
        call = decide(batch.features@model.gate)
        ranks = model.rank(np.stack(text),np.stack(view))
        cols = {k:choose(z) for k,z in ranks.items()}
        cols.update(call=call,truth=label,first=np.array(first),kind=kind)
        rows.append(cols)
        groups.extend(batch.group+len(ids))
        history.extend(signatures)
        ids.extend(keys)
    require(len(set(ids))==len(ids),"repeated dialogue")
    index = np.asarray(groups)
    data = {k:np.concatenate([v[k] for v in rows]) for k in rows[0]}
    call,truth,first,kind = [data.pop(k) for k in ("call","truth","first","kind")]
    stats,values = {},{}
    for k,pred in data.items():
        stats[k],values[k] = summary(truth,pred,call,index,first,kind)
    b = np.bincount(index)
    for k,mask in [("reply",truth<0),("oracle",call==(truth>=0))]:
        v = np.bincount(index,weights=mask)/b
        stats[k] = dict(hit=float(v.mean()),step_hit=float(mask.mean()))
    tests = contrast(values)
    return dict(files=files,roster=root(sorted(ids)),dialogues=len(ids),decisions=len(index),
            calls=int(support.sum()),active=int((support>0).sum()),methods=stats,contrasts=tests,
            passed=all(t["passed"] for t in tests.values()) and stats["combined"]["hit"]>stats["reply"]["hit"],
            overlap=dict(train=sum(k in prior for k in history),test=sum(k in history_test for k in history),
                         unique=len(set(history))))


def run(repo):
    model,history,info = learn(repo)
    require(info==json.loads((HERE/"frozen.json").read_bytes()),"training freeze changed")
    return dict(training=root(info),**evaluate(repo,model,history))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
