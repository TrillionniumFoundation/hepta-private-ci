"""Evaluate the locked readouts, with exchange restoration, omissions, and exact prices."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import statistics
import sys
import time

import numpy as np

import anchor as a
from anchor import check,s,text
from anchor_fresh import FAMILIES
import slot_score as prev

PIN = "4a9623e37219e7da6c107258a89fd684c29a4eb8f890c43296be140d529e2c99"


def choice():
    raw = (a.HERE/"anchor_lock.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN,"lock")
    rows = json.loads(raw)["table"]
    return {kind:{m:q["trials"][q["pick"]] for m,q in block.items()} for kind,block in rows.items()}


def fresh():
    result = []
    for i,family in enumerate(FAMILIES):
        for flip in (0,1):
            for j,pattern in enumerate(family):
                line = pattern.format(x="AB"[flip],y="BA"[flip])
                check(s.PATTERN.findall(line)==["AB"[flip],"BA"[flip]],"mentions")
                prompt = "Cancel a flight. "+line+"\nPick:"
                result.append(text.Example("air",i,flip,j^flip if j<2 else 2,prompt))
    used = [t.text for p in text.PANELS for t in text.examples(p,("air",))]
    used.extend(t.text for t in prev.fresh("air"))
    check(len({r.text for r in result}-set(used))==96,"repeated text")
    return result


def unit(h,w,u,q):
    return h+u-max(F(51,100),F(q,20)-F(1,10))*(h+w+2*u)


def evaluate(y,z):
    k = len(y)//3
    check(np.array_equal(y,np.tile(np.arange(3),k)),"order")
    counts = a.counts(y,z)
    flips = np.broadcast_to([0,1],(len(y),2))
    yy,zz = (s.restore_classes(v[:,None],flips).ravel() for v in (y,z))
    service = np.zeros((3,3),int)
    np.add.at(service,(yy,zz),1)
    gains,price = {},{}
    for phase in s.task.PHASES:
        actual = s.task.show(yy,zz,phase)
        reference = s.task.show(yy,np.full(len(yy),2),phase)
        change = F(actual["net"])-F(reference["net"])
        check(change==unit(*counts,phase)/(16*k),"price mismatch")
        gains[str(phase)] = str(change)
        price[str(phase)] = actual["net"]
    scores = [a.counts(y[i:i+3],z[i:i+3]) for i in range(0,len(y),3)]
    worst = []
    for j in range(k):
        signed = sorted(unit(*r,20) for r in scores)
        worst.append(str(sum(signed[:k-j])/(16*(k-j))))
    return dict(service=service.tolist(),counts=counts,net=price,gain=gains,worst=worst,
                accepted=int(2*(z<2).sum()),correct=int(2*(y==z).sum()),families=scores)


def panel(test,w,cut,split):
    log = a.logits(test,w)
    actions = a.actions(log,cut)
    stats = evaluate(test.label,actions)
    stats["raw"] = int(2*(a.actions(log,0.)==test.label).sum())
    if split:
        stats["parts"] = [evaluate(test.label[l:r],actions[l:r]) for l,r in ((0,24),(24,36),(36,48))]
    return stats


def route(e,line,kind,w,cut,mode):
    if mode=="ordinary":
        _,h = e.model.forward(e.token.encode(line))
        return e.model.logits(h)
    check(mode=="pair","mode")
    body,flipped = s.canonical(line)
    v = a.encode(e,body,kind,a.shuffled(e.model) if kind=="shuffled" else e.model)
    features = a.Batch(((v[0]-v[1])[None,:],np.r_[v[0]+v[1],1.][None,:]),np.zeros(1,int))
    op = int(a.actions(a.logits(features,w),cut)[0])
    return op^flipped if op<2 else 2


def verify_service(e,w,cut,inputs,test):
    actual = [route(e,r.text,"both",w,cut,"pair") for r in inputs]
    norm = a.actions(a.logits(test,w),cut).reshape(-1,3)
    for r,pred in zip(inputs,actual):
        candidate = norm[r.family][r.teacher^r.order if r.teacher<2 else 2]
        check(pred==(candidate^r.order if candidate<2 else candidate),"restored action")
    tokens = 0
    for line in prev.ORDINARY+prev.ENDS:
        ids = e.token.encode(line)
        original = e.model.logits(e.model.forward(ids)[1])
        current = route(e,line,"both",w,cut,"ordinary")
        check(np.array_equal(original,current),"ordinary path")
        tokens += len(ids)
    return dict(choices=len(actual),unchanged=tokens)


def verify(root):
    locked = choice()
    e = s.h.Engine(root)
    inputs = fresh()
    models = {}
    service = {}
    for name,methods in locked.items():
        train,_ = a.data(e,name)
        test = a.features(e,inputs,name)
        old = a.features(e,prev.fresh("air"),name)
        exposed = a.features(e,text.examples("test",("air",)),name)
        rows = {}
        for method,setting in methods.items():
            reg,cut = setting["reg"],setting["cut"]
            by = {}
            for k in (1,2,3):
                for group in combinations(range(3),k):
                    key = "".join(str(i) for i in group)
                    selected = train.select(np.isin(np.arange(72)//24,group))
                    w = a.fit(selected,reg,method)
                    if k==3:
                        check(setting["hash"]==a.digest(w),"materialization")
                        item = dict(fresh=panel(test,w,cut,True),phrasing=panel(old,w,cut,False),
                                    original=panel(exposed,w,cut,False),hash=a.digest(w),reg=reg,cut=cut)
                        if name=="both" and method=="direct":
                            service = verify_service(e,w,cut,inputs,test)
                    else:
                        result = panel(test,w,cut,False)
                        by[key] = dict(hash=a.digest(w),counts=result["counts"],gain=result["gain"])
            item["sources"] = by
            rows[method] = item
        models[name] = rows
    main = models["both"]["direct"]["fresh"]
    gates = dict(robust=F(main["worst"][2])>0,better=F(main["gain"]["18"])>0)
    for name,method in (("both","bp"),("words","direct"),("shuffled","direct"),("frozen","direct")):
        row = models[name][method]["fresh"]
        gates[name+"_"+method] = all(F(main["gain"][key])>F(row["gain"][key]) for key in ("18","20"))
    return dict(locked=PIN,models=models,gates=gates,service=service,production=False)


def clock():
    return time.perf_counter_ns(),time.process_time_ns()


def elapsed(start):
    return [t-s for t,s in zip(clock(),start)]


def bench(root):
    locked = choice()
    e = s.h.Engine(root)
    results = {}
    for name,methods in locked.items():
        rows = []
        for i in range(9):
            t = clock()
            train = a.features(e,text.examples("train",text.SOURCES),name)
            row = dict(common=elapsed(t))
            for method in (["bp","direct"] if i%2 else ["direct","bp"]):
                setting = methods[method]
                t = clock()
                w = a.fit(train,setting["reg"],method)
                row[method] = elapsed(t)
                check(a.digest(w)==setting["hash"],"timing weights")
            rows.append(row)
        med = {method:[[statistics.median(r[method][j] for r in rows),
                         statistics.median(r[method][j]+r["common"][j] for r in rows),
                         sum(r[method][j]<r["bp"][j] for r in rows)] for j in (0,1)] for method in methods}
        results[name] = dict(rows=rows,summary=med)
    return results


if __name__=="__main__":
    root,report,times = map(Path,sys.argv[1:])
    for name,f in ((report,verify),(times,bench)):
        name.write_text(json.dumps(f(root),sort_keys=True,separators=(",",":"))+"\n")
