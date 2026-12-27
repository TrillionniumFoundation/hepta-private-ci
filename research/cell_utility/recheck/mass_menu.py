"""Development-only model choice for an additive domain correction."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
import numpy as np
from .mass_inputs import need,checked,read_array,teacher,panel,N,D,T,code,digest,PIN
from .mass_direct import best
from .mass_score import decision

UPSTREAM = "2ffce8e66a02834111fae47e9dfceb3aaa3f21b0"
PINS = {"e":"b30d5b174d2169069f22d1a361f2d703cc574cfd1b2f81d992b992592ee0f9e1",
        "v":"3acffd12676f8a90230e1f0f5fbc288903d57c47156819fe789133000f870265"}
REG = (4,16,64,256)
STRENGTH = (0,.125,.25,.5,1,2)


def features(root,k):
    raw = (Path(root)/f"massive_{k}.json").read_bytes()
    need(sha256(raw).hexdigest()==PINS[k],"identity")
    rec = json.loads(raw)
    t = T if k=="e" else 2260
    z = read_array(root,k,"features",rec,(t,63)).astype(float)
    need(np.abs(z).max()<=124,"range")
    return np.column_stack([z/31,np.ones(t)]),rec


def inputs(root):
    task = checked(root,"panel")
    x,e = features(root,"e")
    names,v = features(root,"v")
    need(e["panel"]==PIN["panel"],"E5")
    desc = v["second"]
    need(desc["terms"]==[a.replace("_"," ") for a in task["actions"]],"terms")
    p = names[-60:,:-1].T
    p = np.vstack([p/(4*np.linalg.norm(p,axis=0)),np.zeros(60)])
    y,lang,o = panel(root,False)
    complete = {}
    domains = {}
    for key in "sqm":
        proposal = teacher(root,key,o)[:N,1]
        for k,q in enumerate(proposal):
            if o[q]==o[y[k]]:
                domains[k] = o[q]
            if q==y[k]:
                complete[k] = q
    def table(keys):
        ix = sorted(keys)
        return np.asarray(ix),np.array([domains[j] for j in ix])
    rows = sorted(complete)
    sets = dict(full=table(rows),any=table(domains),partial=table(domains.keys()-complete.keys()))
    need(len(rows)==114 and len(domains)==226,"support size")
    return (x[:D],p,np.array(rows),np.array([complete[j] for j in rows]),
            o,sets,y[N:],lang[N:])


def readout(x,y,p,k,r,beta):
    a = x.T@x+r*np.eye(x.shape[1])
    b = x.T@np.eye(60)[y]
    if k=="shift":
        return np.linalg.solve(a,b+(beta*r)*p)
    return np.linalg.solve(a,b)+beta*p


def services(x,domain,reg):
    return np.linalg.solve(x.T@x+np.eye(x.shape[1])*reg,x.T@np.eye(18)[domain])


def corrected(w,h,o,t):
    return w+t*(h-h.mean(1,keepdims=True))[:,o]


def forced(scores,route,owner):
    return best(np.where(best(route)[:,None]==owner[None,:],scores,-1.e100))


def choose(cases,truth,lang):
    records = []
    for spec,pred in cases:
        good = pred==truth
        counts = [int(good[lang==j].sum()) for j in range(4)]
        records.append([spec,sum(counts),min(counts),counts,decision(pred)])
    pick = max(range(len(records)),key=lambda i:records[i][1:3])
    return dict(choice=records[pick],grid=records)


def select(root):
    x,p,ix,y,o,sets,truth,lang = inputs(root)
    dev = x[N:]
    def sweep(method):
        for reg,beta in product(REG,(0,) if method=="zero" else (.25,.5,1,2)):
            w = readout(x[ix],y,p,method,reg,beta)
            yield [reg,beta],best(dev@w)
    out = {k:choose(sweep(k),truth,lang) for k in ("zero","add","shift")}
    w = readout(x[ix],y,p,"shift",*out["shift"]["choice"][0])
    for name,(rows,d) in sets.items():
        h = {reg:services(x[rows],d,reg) for reg in REG}
        paths = (([r,t],best(dev@corrected(w,h[r],o,t))) for r,t in product(REG,STRENGTH))
        out[name] = choose(paths,truth,lang)
        hard = (([r],forced(dev@w,dev@h[r],o)) for r in REG)
        out["hard_"+name] = choose(hard,truth,lang)
    return dict(models=out,features=digest(x.tolist()),menu=digest(p.tolist()),
                tables={k:[len(i),digest([i.tolist(),z.tolist()])] for k,(i,z) in sets.items()})


if __name__=="__main__":
    print(code(select(sys.argv[1])))
