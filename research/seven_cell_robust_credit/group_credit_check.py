"""Reconstruct A models and all visible B scores without the GEPA or HIA runtime."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from coverage_check import raw_table as second
from group_credit_review import MENU,evidence
from price_dual_check import terms
from price_memory_check import scalar
from retention_check import columns,raw_table as first
from weekly_frozen import encode
from weekly_verify import read_json,require


def design(table,metadata,g,train):
    x = {k:[] for k in "SFM"}
    y = []
    for col in range(g+1,371,10):
        p,cut = metadata[col]
        z = table[col]
        for j in range(28,len(z),28):
            current,hist = z[j-28:j],z[:j-28]
            built = columns(current,hist,p)
            x["S"].append(built["slow"])
            x["F"].append(built["flat"])
            v = built["flat"].copy()
            v[:,[16,17,18,19,20,31,32,33,34]] = scalar(current,hist,p,"M")
            x["M"].append(v)
            if train:
                errors = [abs(a-b) for a,b in zip(current,z[j:j+28],strict=True)]
                denominator = 28*p+sum(errors)
                y.extend([(d/denominator,(d+p)/denominator) for d in errors])
            else:
                y.append((current,p,cut,col,j))
    return {k:np.vstack(v) for k,v in x.items()},np.asarray(y) if train else y


def loss(scores,task,labels):
    current,p,cut,col,j = task
    keep = [u>cut for u in current]
    ranks = sorted(range(28),key=lambda i:(scores[i],keep[i],-i),reverse=True)
    active = frozenset(ranks[:sum(keep)])
    d = [abs(u-labels[col][j+i]) for i,u in enumerate(current)]
    value = sum(p if i in active else v for i,v in enumerate(d))
    return value*10**6//(sum(d)+28*p)


def audit(root,label,w):
    read = first if label=="retention" else second
    report = read_json(f"group_credit_{label}{w}.json")
    groups = report["groups"]
    a,b = [read(root/label/"parts",w,k,n) for k,n in [("A",140),("B",112)]]
    price = {k:terms(seq) for k,seq in a.items()}
    learn = [design(a,price,g,True) for g in range(10)]
    query = [design(b,price,g,False) for g in range(10)]
    traces = sha256()
    models = sha256()
    counts = Counter()
    for name in MENU:
        v,j,width = name[0],int(name[1]),int(name[3:])
        for first_group in range(0,10,width):
            block = learn[first_group:first_group+width]
            reg = ExtraTreesRegressor(n_estimators=48,max_features=.75,min_samples_leaf=12,
                                       random_state=32150+first_group,n_jobs=1)
            reg.fit(np.concatenate([x[v] for x,_ in block]),np.concatenate([y[:,j] for _,y in block]))
            models.update(encode(reg))
            counts["models"] += 1
            for g in range(first_group,first_group+width):
                x,requests = query[g]
                spec = groups[g]
                predictions = np.rint(reg.predict(x[v])*10**6).astype("<i8").reshape(-1,28)
                traces.update(predictions.tobytes())
                visible = 3 if name in spec["tail"] else 2
                for week in range(visible):
                    paid = sum(loss(predictions[t].tolist(),requests[t],b) for t in range(week,111,3))
                    baseline = spec["early"][name][week] if week<2 else spec["tail"][name]
                    require(paid==baseline,"scores")
                    counts["unique"] += 37
                counts["unobserved"] += (3-visible)*37
    require(models.hexdigest()==report["models"] and traces.hexdigest()==report["predictions"],"trace")
    counts["gepa"] += sum(g["calls"] for g in groups)
    counts["repeated"] += counts["gepa"]-counts["unique"]
    require(counts["repeated"]==10*16*74 and counts["unique"]+counts["unobserved"]==10*18*111,"budget")
    return counts


if __name__=="__main__":
    root = Path(sys.argv[1])
    out = {}
    for label in ("retention","coverage"):
        evidence(label)
        out[label] = sum((audit(root,label,w) for w in range(3)),Counter())
    print(json.dumps(out,sort_keys=True,indent=2))
