"""Rebuild the annual C clock from scratch and check each published decision and settlement."""
import json
import os
from pathlib import Path
import sys

import numpy as np

from quarter_bare import mapped
from sense_prepare import HERE,check,digest,pin
from year_clock import outcome,read_past,snapshots
from year_data import LOCK,TOTAL,series


def tree_vote(forest,x):
    # Independent iterative walker. Only the original, unpacked tests and leaves enter.
    index = np.arange(len(x))
    value = np.full(len(x),forest["start"])
    for tree in forest["trees"]:
        node = np.zeros(len(x),dtype=np.int32)
        pending = index
        lookup = np.array([v if len(v)==4 else [-1,v[0],0,0] for v in tree])
        col = lookup[:,0].astype(np.int32)
        split = lookup[:,1]
        child = lookup[:,2:].astype(np.int32)
        for _ in range(len(tree)):
            now = node[pending]
            branch = col[now]>=0
            if not branch.any():
                break
            pending = pending[branch]
            now = now[branch]
            direction = x[pending,col[now]]>split[now]
            node[pending] = child[now,direction.astype(np.int8)]
        check(np.all(col[node]<0),"walk")
        value += split[node]
    check(np.isfinite(value).all(),"finite")
    return (value>0).astype(np.uint8)


def design(data):
    raw = data[:,4:19]
    d = raw[:,:3]
    q = np.minimum(data[:,1],64)
    prefix = np.column_stack([d,abs(128-d),q])
    null = np.zeros_like(data[:,19:23])
    dual = np.column_stack([prefix,data[:,-8:]])
    return dict(raw=raw,dual=dual,instant=np.column_stack([prefix,null,null]),
                recent=np.column_stack([prefix,data[:,19:23],null]),
                slow=np.column_stack([prefix,null,data[:,-4:]]),wide=np.column_stack([raw,dual]))


def read(name):
    return json.loads((HERE/("year_"+name+".json")).read_bytes())


def verify(repo,kernel,train,trial):
    results,b = read("test"),read("validate")
    check(results["ticket"]==digest(HERE/"year_validate.json"),"B receipt")
    check(results["code"]==digest(HERE/"year_score.py") and
          results["online"]["code"]==digest(HERE/"year_online.py"),"C programs")
    check(b["actions"]==digest(train/"actions") and digest(train/"past")==read("data")["files"]["past"],"A/B")
    for i,k in enumerate(["synthetic","perturb"]):
        case = read(k)
        check(case["kind"]==k and case["ticket"]==results["ticket"],"perturbation")
        if i:
            check(case["online"]==original["online"] and case["scores"]!=original["scores"] and
                  case["future"]!=original["future"],"future invariance")
        original = case
    values = np.array([v for i,v in series(repo,"Test")],dtype="<i8")
    check(pin(values.tobytes())==results["future"],"test")
    data = np.zeros((5,TOTAL,31),dtype="<i2")
    scores = np.zeros((5,TOTAL,3),dtype="<i8")
    owned = []
    try:
        native = mapped(kernel,LOCK,"year",owned)["year_credit"]
        for j,(number,past,s) in enumerate(read_past(train/"past")):
            n = len(past)
            x = past+tuple(values[j].tolist())
            for t,state in snapshots(x[:n+4],s):
                if t<n:
                    continue
                step = t-n
                data[step,j] = [number,t,0,n]+state
                old,signal,truth = x[t-1:t+2]
                a,c,g = outcome(old,signal,truth,s)
                packed = native(abs(truth-old),abs(truth-signal),s)
                check(packed==a*2048+c and g==a-c-64,"HIA settlement")
                scores[step,j] = (a,c,g)
    finally:
        for fd in owned:
            os.close(fd)
    check(pin(scores.tobytes())==results["scores"]==digest(trial/"cost"),"settlements")
    frames = results["online"]["frames"]
    names = results["online"]["order"]
    check(len(frames)==5 and len(set(names))==len(names)==11,"schema")
    for t,frame in enumerate(frames):
        check(frame["state"]==pin(data[t].tobytes()) and frame["t"]==t,"state")
        delivered = values[:,t-1].tobytes() if t else b""
        check(frame["visible"]==pin(delivered),"free observations")
    rows = data.reshape(-1,31)
    X = design(rows)
    decisions = {"skip":np.zeros(len(rows),dtype=np.uint8),"all":np.ones(len(rows),dtype=np.uint8)}
    for k,x in X.items():
        path = train/"fit"/k
        ticket = read("fit_"+k)
        check(ticket["checkpoint"]==digest(path),"model")
        forest = json.loads(path.read_bytes())["raw"]
        decisions[k] = tree_vote(forest,x)
        if k=="dual":
            other = x.copy().reshape(5,TOTAL,-1)
            other[:,:,-8:] = np.roll(other[:,:,-8:],-1,axis=1)
            decisions["misbound"] = tree_vote(forest,other.reshape(len(x),-1))
    strata = np.digitize(rows[:,3],bins=[20,40])
    for key,field in (("issued","selected"),("parent","parent")):
        decisions[key] = np.choose(strata,[decisions[r[field]] for r in b["decisions"]])
    matrix = np.stack([decisions[k] for k in names],axis=1).reshape(5,TOTAL,len(names))
    check(matrix.dtype==np.uint8,"matrix")
    for t,f in enumerate(frames):
        check(f["actions"]==pin(matrix[t].tobytes())==digest(trial/("order_"+str(t))),"actions")
    gain = scores[:,:,2].reshape(-1)
    for layer,report in enumerate(results["layers"]+[results["aggregate"]]):
        use = strata==layer if layer<3 else strata>=0
        for k,action in decisions.items():
            info = report["policies"][k]
            selected = (action==1)&use
            check(info["buys"]==int(selected.sum()) and info["gain"]==int(gain[selected].sum()),"gains")
            check(info["loss"]==int(scores.reshape(-1,3)[np.flatnonzero(use),action[use]].sum()),"loss")
    # Post hoc negative controls, each with a zero threshold and no fitted parameters.
    policies = dict(previous=rows[:,19]>1088,recent_four=rows[:,19:23].sum(axis=1)>4352,
                    slow_gain=rows[:,29]>1088,fast_gain=rows[:,25]>1088)
    extra = {k:dict(buys=int(a.sum()),gain=int(gain[a].sum())) for k,a in policies.items()}
    return dict(code=digest(Path(__file__)),trial=digest(HERE/"year_test.json"),native_settlements=len(gain),
                frames=len(frames),reconstructed=len(gain)*len(names),synthetic_invariance=True,
                state_words=int(data.size),extra=extra,checked=[f["actions"] for f in frames])


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
