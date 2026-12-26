"""Factor the two-day rotation into reset and later weeks, in train and test."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from london_index import sample,from_time
from memory_dev import matrix
from meter_source import HERE,check
from weekly_data import build
from weekly_enrich import fitted,values
from weekly_rank import priority

ARMS = ("00","10","01","11")


def arms(features,firsts):
    base = features["median"]
    alt = features["wrong_day"]
    check(np.array_equal(alt[:,20],base[:,20]),"history length")
    first = (base[:,20:21]==0)
    check(int(first.sum())==28*firsts,"count")
    return {k:np.where(np.where(first,k[0]=="1",k[1]=="1"),alt,base) for k in ARMS}


def panel(folder,w,g,ref):
    first = from_time(w).date()
    a,b,c = [sample(folder,w,g,k) for k in ("A","B","C")]
    _,y,models = build([a,b],first)
    train = arms(matrix([(a,7),(b,42)],models,first),len(a)+len(b))
    test = arms(matrix([(c,70)],models,first),len(c))
    raw = np.asarray(list(c.values())).reshape(-1,28,3)
    p = np.repeat([models[col]["p"] for col in c],5)[:,None]
    cut = np.repeat([models[col]["shared"]["cut"] for col in c],5)[:,None]
    old = raw[:,:,1]
    base = (old>cut).astype(int)
    err = abs(old-raw[:,:,2])
    quota = base.sum(axis=1,keepdims=True)
    divisor = 28*p+err.sum(axis=1,keepdims=True)
    record = {}
    for fit,design in train.items():
        reg = fitted("extra_direct",design,y,32150+g)
        actions = {}
        for name,obs in test.items():
            q = values("extra_direct",reg,obs).reshape(-1,28)
            bits = priority(q,base)>=28-quota
            check(np.all(bits.sum(axis=1,keepdims=True)==quota),"quota")
            actions[name] = bits.reshape(-1,5,28)
            loss = (np.where(bits,p,err).sum(axis=1,keepdims=True)*1000000//divisor)
            hits = (bits==(err>p)).sum(axis=1)
            row = np.stack([loss.reshape(-1,5).sum(axis=0),hits.reshape(-1,5).sum(axis=0)])
            record[fit+name] = row
            if fit==name and name in ("00","11"):
                prev = ref["median" if name=="00" else "wrong_day"]
                check(sha256(bits.astype("u1").tobytes()).hexdigest()==prev["actions"],"native replay")
                check(row.sum(axis=1).tolist()==[prev["loss"],prev["hits"]],"observed")
        for ns,ts in product(ARMS,repeat=2):
            if ns[0]==ts[0]:
                check(np.array_equal(actions[ns][:,0],actions[ts][:,0]),"reset isolation")
            if ns[1]==ts[1]:
                check(np.array_equal(actions[ns][:,1:],actions[ts][:,1:]),"later isolation")
    return record


def evaluate(folder,w):
    check(w in range(4),"disclosed waves")
    source = json.loads((HERE/f"memory_dev{w}.json").read_bytes())
    groups = [panel(folder,w,g,item) for g,item in enumerate(source["groups"])]
    check(len(groups)==10,"groups")
    result = {}
    for k in groups[0]:
        delta = np.stack([row[k]-row["0000"] for row in groups])
        cost = delta[:,0].sum(axis=1)
        correct = delta[:,1].sum(axis=1)
        result[k] = dict(loss=delta[:,0].sum(axis=0).tolist(),hits=delta[:,1].sum(axis=0).tolist(),
                         wins=int((cost<0).sum()),joint=int(((cost<0)&(correct>=0)).sum()))
    return dict(wave=w,delta=result)


if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]),int(sys.argv[2])),sort_keys=True,indent=2))
