"""Menu priors trained and selected on the original panel. No access to second-panel labels in fit."""
from dataclasses import dataclass
from hashlib import sha256
import sys
from time import perf_counter_ns as now
import numpy as np

from massive_cell import (demonstrations,gradient,infer,respond)
from massive_data import FRONT,N,ROOT,checked,dataset,unpack
from massive_graph import e5
from massive_panel import LANG,body,digest,order,require

SECOND = "3acffd12676f8a90230e1f0f5fbc288903d57c47156819fe789133000f870265"
META = "f05d42ad8ab18ad76f6f206a3e9b0b6cb1f2819bc655725afc8b6e0ca0372e1b"
WEIGHTS = (4,16,64,256)
SCALE = (.25,.5,1,2)
METHODS = ("zero","add","shift")


@dataclass(frozen=True)
class Data:
    description:dict
    x:np.ndarray
    p:np.ndarray
    examples:np.ndarray
    y:np.ndarray
    language:np.ndarray
    exact:np.ndarray
    earlier:np.ndarray


def matrix(z):
    return np.column_stack([z.astype(float)/31,np.ones(len(z))])


def external(task):
    meta = checked(ROOT/"massive_v.json",SECOND)
    desc = meta["second"]
    require(digest(desc)==META and desc["terms"]==[k.replace("_"," ") for k in task.doc["actions"]],
            "description")
    m = desc["count"]
    keys = desc["selection"]
    first = {r[1] for r in task.examples}
    ids = [str(i) for i,_ in keys]
    require(len(ids)==len(set(ids))==m//10==220 and not first&set(ids) and sorted(ids,key=order)==ids,
            "new panel")
    require(desc["normalized"]==desc["exact"] and desc["overlap"]==desc["all_prior"],"normalization")
    raw = unpack(ROOT,"massive_v_features",meta["streams"]["features"],(m+60,63),"i1",True)
    require(np.max(np.abs(raw.astype(int)))<=124,"projection")
    h = raw[m:].astype(float)
    length = np.linalg.norm(h,axis=1)
    require((length>0).all(),"label vector")
    p = np.vstack([(h/(4*length[:,None])).T,np.zeros(60)])
    return Data(desc,matrix(e5()[:FRONT]),p,matrix(raw[:m]),np.repeat([j for i,j in keys],10),
                np.tile(np.arange(10),len(keys)),np.array([c=="1" for c in desc["exact"]]),
                np.array([c=="1" for c in desc["all_prior"]]))


def direct(x,y,p,method,scale,beta):
    require(method in METHODS and scale in WEIGHTS and
            (beta==0 if method=="zero" else beta in SCALE),"method")
    a = x.T@x+scale*np.eye(x.shape[1])
    b = x.T@np.eye(60)[y]
    if method=="shift":
        return np.linalg.solve(a,b+scale*beta*p)
    return np.linalg.solve(a,b)+beta*p


def score_dev(z,truth,owner):
    pred = respond(z,owner)
    hits = (pred==truth).reshape(-1,4).sum(axis=0)
    return [int(hits.sum()),int(hits.min()),hits.tolist()]


def tune(x,labels,rows,prior,dev,expected,owner):
    require(len(x)==N and max(rows)<N and len(dev)==len(expected)==FRONT-N,"split")
    report = {}
    fit = {}
    costs = {}
    for method in METHODS:
        tic = now()
        choices = {}
        grid = []
        for lam in WEIGHTS:
            for factor in ((0,) if method=="zero" else SCALE):
                w = direct(x[rows],labels,prior,method,lam,factor)
                total,worst,hits = score_dev(dev@w,expected,owner)
                grid.append([lam,factor,total,worst,hits])
                choices[(-total,-worst,lam,factor)] = w
        best = min(choices)
        fit[method] = choices[best]
        costs[method] = now()-tic
        report[method] = dict(grid=grid,pick=list(best[2:]))
    return report,fit,costs


def fitted(task,data,demos):
    r,y = demos["center"].admit(15,7)
    x,p = data.x,data.p
    report,fit,costs = tune(x[:N],y,r,p,x[N:],task.action[N:FRONT],task.owner)
    fit["prior"] = p
    fit["old"] = direct(x[r],y,p,"zero",4,0)
    fit["oracle"] = direct(x[:N],task.action[:N],p,"zero",4,0)
    lam,factor = report["shift"]["pick"]
    for who in range(1,8):
        idx,v = demos["center"].admit(15,who)
        fit["source"+str(who)] = direct(x[idx],v,p,"shift",lam,factor)
        if who==2:
            fit["old_q"] = direct(x[idx],v,p,"zero",4,0)
    require(np.array_equal(fit["shift"],fit["source7"]),"same training data")
    started = now()
    bp = gradient(x[r],y)
    costs["bp_once"] = now()-started
    return fit,bp,report,costs


def paired(left,right,truth):
    a = (left==truth).reshape(-1,10)[:,4:]
    b = (right==truth).reshape(-1,10)[:,4:]
    delta = a.sum(1)-b.sum(1)
    return dict(wins=int((a&~b).sum()),losses=int((b&~a).sum()),
                by_source=[int((delta>0).sum()),int((delta==0).sum()),int((delta<0).sum())],
                changes=(a.sum(0)-b.sum(0)).tolist(),
                distribution=np.bincount(6+delta,minlength=13).tolist())


def panels(data,demo):
    labels = demo.admit(15,7)[1]
    supported = np.isin(data.y,labels)
    old = data.language<4
    return dict(all=np.ones_like(old),seen=old,new=~old,known=~old&supported,missing=~old&~supported,
                clean=~data.exact,disjoint=~data.earlier,new_clean=~old&~data.exact,
                new_disjoint=~old&~data.earlier)


def measure(task,data,sets,outputs,primary):
    results = {}
    for key,v in outputs.items():
        require(v.shape==data.y.shape and np.min(v)>=0 and np.max(v)<60,"prediction")
        domain = task.owner[v]==task.owner[data.y]
        hit = v==data.y
        groups = {n:[int(domain[m].sum()),int(hit[m].sum())] for n,m in sets.items()}
        results[key] = dict(score=groups,test=hit.reshape(-1,10).sum(axis=0).tolist(),
                            actions=sha256(v.astype(np.uint8).tobytes()).hexdigest(),
                            paired=paired(outputs[primary],v,data.y))
    return results


def evaluate():
    task,bank = dataset()
    demo = demonstrations(task,bank)
    data = external(task)
    fit,bp,report,costs = fitted(task,data,demo)
    outputs = {k:respond(data.examples@w,task.owner) for k,w in fit.items()}
    outputs["bp"] = infer((bp,None),data.examples,task.owner)
    sets = panels(data,demo["center"])
    results = measure(task,data,sets,outputs,"shift")
    def gain(k,name):
        return results["shift"]["score"][name][1]-results[k]["score"][name][1]
    tests = [gain(k,"new") for k in ("zero","prior","bp")]+[gain("zero","missing")]
    obj = dict(source=SECOND,support=sorted(set(demo["center"].admit(15,7)[1].tolist())),grid=report,
               counts={k:int(v.sum()) for k,v in sets.items()},langs=LANG,
               primary="shift",advantages=tests,passed=min(tests)>0,results=results)
    return obj,costs


if __name__=="__main__":
    result,costs = evaluate()
    sys.stdout.buffer.write(body(result)+b"\n")
    print(costs,file=sys.stderr)
