"""Freeze A-only context allocation policies and two non-cell controls."""
from collections import Counter
from pathlib import Path
import json
import sys

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from dialogue_native import Native,CELLS,unpack
from dialogue_text import CUT,training,load_readout,router,predict,token
from dialogue_source import HERE,check,digest,dump,put

TEXT="8b5b20b49aa42dc0192af9c603e2d186e2bc35d1143993feb772e63d81a29a01"
FILES=("dialogue_text.py","dialogue_source.py","dialogue_native.py","dialogue_cells.hepta",
       "dialogue_kernel.json","dialogue_credit.py","DIALOGUE_PLAN.md")


def model():
    file=HERE/"dialogue_readout.json"
    check(digest(file)==TEXT,"trained scores")
    lock=json.loads(file.read_bytes())
    check(digest(HERE/"dialogue_text.py")==lock["source"],"prediction rules")
    return lock


def visible_features(conf,row,schema):
    peak,second,_=sorted(conf,reverse=True)
    seq=token(row[5])
    offered=[k[0] for s in row[4] for k in schema[s].values()]
    return [peak-second,*conf,peak,second,conf.index(peak),row[3],len(row[4]),len(seq),len(set(seq)),
            len(row[5]),len(offered),offered.count(2),int("?" in seq)]


def single_threshold(features,gain):
    counts=Counter()
    for x,d in zip(features,gain,strict=True):
        counts[x[0]]+=d
    threshold=-1
    best=current=0
    for margin in sorted(counts):
        current+=counts[margin]
        if current>best:
            threshold=margin
            best=current
    return threshold,best


def apply_tree(forest,features):
    columns=np.asarray(features,dtype=np.float64).T
    result=np.full(len(features),forest["start"],dtype=np.float64)
    for tree in forest["trees"]:
        def add(node,indices):
            x=tree[node]
            if len(x)==1:
                result[indices]+=x[0]
            else:
                feature,threshold,lower,upper=x
                go=columns[feature,indices]<=threshold
                add(lower,indices[go])
                add(upper,indices[~go])
        add(0,np.arange(len(features)))
    return result


def fit_tree(features,gain):
    tree=HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=15,l2_regularization=100,
                                       early_stopping=False,random_state=241225)
    with threadpool_limits(limits=1):
        tree.fit(features,gain)
        # Export plain numerical tests only. No pickles are passed to inference.
        trees=[]
        for (predictor,) in tree._predictors:
            parts=[]
            for row in predictor.nodes:
                check(not row['is_categorical'],"continuous split")
                if row["is_leaf"]:
                    parts.append([float(row["value"])])
                else:
                    parts.append([int(row["feature_idx"]),float(row["num_threshold"]),
                                  int(row["left"]),int(row["right"])])
            trees.append(parts)
        state=dict(trees=trees,start=float(tree._baseline_prediction.item()))
        delta=apply_tree(state,features)-tree.predict(features)
        check(float(np.abs(delta).max())<1e-12,"tree export")
        return state


def run(api,src,folder,out):
    out.mkdir(mode=0o700)
    lock=model()
    counts,_=router(folder,lock)
    schema,turns,history,labels=training(src)
    rows=turns[CUT:]
    truth=labels[CUT:]
    past=history[CUT:]
    conf,free=predict(load_readout(folder,"free",lock),rows,[[]]*len(rows),schema,counts)
    indices=[i for i,row in enumerate(rows) if row[3]]
    _,paid=predict(load_readout(folder,"paid",lock),[rows[i] for i in indices],[past[i] for i in indices],
                   schema,counts)
    table=[0]*(49+CELLS)
    buckets=np.zeros((31,CELLS,2),dtype="<i4")
    y=[]
    features=[]
    groups=[]
    accurate=sum(p==t for p,t in zip(free,truth,strict=True))
    for i,answer in zip(indices,paid,strict=True):
        item=rows[i]
        code=api.identify(conf[i],item[3],len(item[4]))
        d=api.add(table,code,free[i]==truth[i],answer==truth[i])
        y.append(d)
        features.append(visible_features(conf[i],item,schema))
        groups.append(code)
        buckets[item[1]-97,code,0]+=1
        buckets[item[1]-97,code,1]+=d
    vote=[api.vote(table,g) for g in range(CELLS)]
    check(unpack(table[0])==(len(y),sum(y)),"global gain")
    check(all(unpack(table[49+g])==tuple(buckets[:,g].astype(np.int64).sum(0)) for g in range(CELLS)),"folds")
    threshold,limit=single_threshold(features,y)
    tree=fit_tree(features,y)
    reg=apply_tree(tree,features)
    put(out/"shards.bin",buckets.tobytes())
    put(out/"policy.json",dump(dict(table=table,boosting=tree,threshold=threshold)))
    sell=[vote[g] for g in groups]
    policies=dict(full=[True]*len(y),cell=[v&1 for v in sell],coarse=[v&2 for v in sell],
                  leaf=[v&4 for v in sell],margin=[x[0]<=threshold for x in features],boost=reg>0)
    result={}
    for name,buy in policies.items():
        orders=sum(map(bool,buy))
        net=sum(d for d,b in zip(y,buy,strict=True) if b)
        result[name]=dict(orders=orders,gain=net,score=32*accurate+net)
    check(limit==result["margin"]["gain"],"max threshold")
    return dict(source={k:digest(HERE/k) for k in FILES},text=TEXT,turns=len(rows),available=len(y),free=accurate,
                labels=dict(Counter(y)),policy=digest(out/"policy.json"),panels=digest(out/"shards.bin"),
                calls=dict(api.calls),support=sum(bool(v) for v in table[49:]),threshold=threshold,
                fitted_only=result,words=vote)


if __name__=="__main__":
    image,root,folder,dest=map(Path,sys.argv[1:])
    api=Native(image)
    try:
        print(json.dumps(run(api,root,folder,dest),sort_keys=True,indent=2))
    finally:
        api.close()
