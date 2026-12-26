"""Factorial comparison of price normalization, context and blockwise training."""
from collections import Counter
from hashlib import sha256
from itertools import combinations,product
import json
import os
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from price_memory import first,second,segment
from quarter_bare import mapped
from weekly_frozen import encode
from weekly_swap import LOCK,select
from weekly_verify import choose,cost,fingerprint,prices,read_json,require

WIDTH = (1,2,10)
VIEWS = "FSM"


def targets(table,terms,g,n,observed):
    centered = []
    for col in range(g+1,371,10):
        seq = table[col]
        p = terms[col][0]
        for j in range(0,28*n,28):
            d = [abs(seq[i]-seq[i+28]) for i in range(j,j+28)]
            z = sum(d)+28*p
            centered.extend((v+p)/z for v in d)
    z = observed[:,0].reshape(-1,28)
    t = np.asarray(centered).reshape(-1,28)
    require(len(t)==37*n and np.max(np.abs(t.sum(axis=1)-1))<1e-12,"mass")
    require(np.max(np.abs(t-z+z.mean(axis=1)[:,None]-1/28))<1e-12,"offset")
    return np.column_stack((z.ravel(),t.ravel()))


def prepare(a,b,c,terms,g):
    da,ya = segment(a,terms,g,4,True)
    db,yb = segment(b,terms,g,3,True)
    dc,tasks = segment(c,terms,g,5,False)
    x = {k:np.vstack([da[k],db[k]]) for k in VIEWS}
    y = np.vstack((targets(a,terms,g,4,ya),targets(b,terms,g,3,yb)))
    require(y.shape==(7252,2) and all(v.shape==(7252,35) for v in x.values()),"data")
    return x,y,dc,tasks


def evaluate(scores,tasks,rank,tape):
    fixed = np.rint(scores*10**6).astype("<i8")
    require(0<=fixed.min()<=fixed.max()<=10**6,"unit")
    tape.update(fixed.tobytes())
    sums = Counter()
    actions = []
    for line,(x,y,p,parent) in zip(fixed,tasks,strict=True):
        values = line.tolist()
        chosen,_ = select(rank,values,[0]*28,parent)
        require(chosen==choose(values,parent) and sum(chosen)==sum(parent),"rank")
        loss,hits = cost(x,y,p,chosen)
        sums.update(loss=loss,hits=hits,reads=sum(chosen))
        actions.append(chosen)
        tape.update(bytes(chosen))
    return [sums[k] for k in ("loss","hits","reads")],np.asarray(actions,dtype=np.uint8)


def run(parts,label,w,native):
    require(label in ("retention","coverage") and w in range(3),"scope")
    parse = first if label=="retention" else second
    a,b,c = [parse(parts,w,k,n) for k,n in [("A",140),("B",112),("C",168)]]
    terms = prices(a)
    prior = read_json(f"price_memory_{label}{w}.json")
    data = [prepare(a,b,c,terms,g) for g in range(10)]
    groups = [{} for _ in data]
    handles = []
    result = {}
    records = {}
    try:
        rank = mapped(native,LOCK,"weekly",handles)["weekly_key"]
        for v,j,width in product(VIEWS,range(2),WIDTH):
            arm = f"{v}{j}x{width}"
            state = sha256()
            tape = sha256()
            nodes = sizes = 0
            actions = []
            for g in range(0,10,width):
                block = data[g:g+width]
                x = np.vstack([r[0][v] for r in block])
                y = np.concatenate([r[1][:,j] for r in block])
                forest = ExtraTreesRegressor(n_estimators=48,max_features=.75,min_samples_leaf=12,
                                              random_state=32150+g,n_jobs=1)
                forest.fit(x,y)
                payload = encode(forest)
                state.update(payload)
                sizes += len(payload)
                nodes += sum(tree.tree_.node_count for tree in forest.estimators_)
                for i,(_,_,dc,tasks) in enumerate(block,g):
                    pred = np.stack([tree.predict(dc[v]) for tree in forest.estimators_])
                    scores = pred.mean(axis=0).reshape(-1,28)
                    groups[i][arm],bits = evaluate(scores,tasks,rank,tape)
                    require(groups[i][arm][2]==prior["groups"][i]["F0"][2],"quota")
                    actions.append(bits)
            if width==1 and not j:
                require(tape.hexdigest()==prior["trace"][v+"0"] and
                        state.hexdigest()==prior["training"][v+"0"],"reproduce")
                for row,old in zip(groups,prior["groups"],strict=True):
                    require(row[arm]==old[v+"0"][:3],"score")
            records[arm] = np.stack(actions)
            result[arm] = dict(nodes=nodes,bytes=sizes,trace=tape.hexdigest(),training=state.hexdigest())
    finally:
        while handles:
            os.close(handles.pop())
    def delta(a,b):
        changed = a!=b
        require(np.all(changed.sum(axis=2)%2==0),"swaps")
        return [int(changed.any(axis=2).sum()),int(changed.sum())//2]
    contrasts = {f"{i}-{j}":delta(records[f"S1x{i}"],records[f"S1x{j}"]) for i,j in combinations(WIDTH,2)}
    primary = {name:delta(item,records["S1x10"]) for name,item in records.items()}
    return dict(label=label,wave=w,code=fingerprint(Path(__file__)),kernel=LOCK,
                groups=groups,artifacts=result,changed=contrasts,versus_primary=primary)


if __name__=="__main__":
    parts,label,w,native = sys.argv[1:]
    answer = run(Path(parts),label,int(w),Path(native))
    print(json.dumps(answer,sort_keys=True,separators=(",",":")))
