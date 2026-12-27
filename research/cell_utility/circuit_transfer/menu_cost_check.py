"""Verify two machine receipts, sealed choices and the linear optimization identity."""
from pathlib import Path
import sys
import json
import numpy as np
import menu_cost as c

m = c.m


def saved():
    x,a = [json.loads((m.HOME/("menu_cost_"+k+".json")).read_bytes()) for k in ("x86","arm")]
    m.check(x["actions"]==a["actions"] and x["result"]==a["result"])
    for doc in (x,a):
        m.check(not doc["production"] and not doc["settlement"])
        m.check(doc["quartiles"]==c.timing(doc["ns"]))
        m.check(set(doc["result"])==set(doc["ns"]) and len(doc["result"])==4)
        for key,row in doc["result"].items():
            m.check(set(row["scores"])==set(doc["ns"][key])==set(c.METHODS))
            stat = row["paired"]
            delta = [int(i) for i,n in stat["histogram"].items() for _ in range(n)]
            m.check(len(delta)==232 and max(map(abs,delta))<=6 and c.paired(delta)==stat)
            hits = row["scores"]
            m.check(sum(hits["direct"][4:])-sum(hits["ce80"][4:])==stat["delta"])
            m.check(row["wins"][0]-row["wins"][1]==stat["delta"])
    return x


def objective(u,t,w):
    return (np.square(u@w-t).sum()+4*np.square(w).sum())/2


def check_head(x,y,i,k):
    direct, = c.fit(x,y,i,k,"direct")
    adam, = c.fit(x,y,i,k,"lin80")
    u,t = x[i],np.eye(k)[y[i]]
    delta = adam-direct
    difference = objective(u,t,adam)-objective(u,t,direct)
    gap = (np.square(u@delta).sum()+4*np.square(delta).sum())/2
    normal = np.linalg.norm(u.T@(u@direct-t)+4*direct)
    m.check(normal<1e-9 and abs(difference-gap)<1e-10 and gap>=0)
    return {"gap":float(gap),"residual":float(normal),"identity_error":float(abs(difference-gap))}


def audit(base,extra,seal):
    receipts = saved()
    groups,labels = c.inputs(base,extra)
    raw = json.loads(seal.read_bytes())
    m.check(m.digest(raw)==receipts["actions"])
    actions = {k:{op:np.asarray(v) for op,v in d.items()} for k,d in raw.items()}
    m.check(c.summarize(actions,labels)==receipts["result"])
    z = {}
    for key,(x,y,i,j,q,cat) in groups.items():
        t = actions[key]
        test = labels[1]>=4
        d = (t["direct"]!=t["lin80"])[test]
        z[key] = dict(changed=int(d.sum()),domain=check_head(x,cat[y],i,18),
                      intent=check_head(x,y,j,60))
    return z


if __name__=="__main__":
    print(m.encode(audit(*map(Path,sys.argv[1:]))).decode())
