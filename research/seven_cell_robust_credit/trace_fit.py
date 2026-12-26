"""Assign paired net gains on A only. No validation dialogues are needed here."""
from collections import Counter
import json
from pathlib import Path
import sys
from dialogue_credit import fit_tree,apply_tree,single_threshold
from trace_source import HERE,check,digest,dump,put
from stack_live import Stack
from trace_text import training,predict
from trace_state import features,Tree,pack_tree,NARROW

TEXT="0f45a33701db91ff2a40ef0f37cf7ce43b289bfffdba481cf50842d1d6a3e0e1"
INPUTS=("TRACE_PLAN.md","trace_train.json","trace_readout.json","trace_source.py","trace_state.py","trace_fit.py",
        "trace_text.py","dialogue_credit.py","dialogue_text.py","forest_live.py","stack_lock.json","stack_live.py")


def readout():
    path=HERE/"trace_readout.json"
    check(digest(path)==TEXT,"readout")
    return json.loads(path.read_bytes())


def fit(api,root,models,folder):
    lock=readout()
    data,past,labels=training(root,"A")
    free,values=predict(models,lock,"free",data,[[]]*len(data))
    vectors,state=features(api,data,values)
    purchase=[i for i,r in enumerate(data) if r[3]>0]
    paid,_=predict(models,lock,"paid",[data[i] for i in purchase],[past[i] for i in purchase])
    gains=[]
    for i,answer in zip(purchase,paid,strict=True):
        a,b=(int(v==labels[i]) for v in (free[i],answer))
        value=api.f["talk_credit"](a,b)-33
        check(value==32*(b-a)-1,"credit")
        gains.append(value)
    cut,single=single_threshold([vectors["instant"][i] for i in purchase],gains)
    policies={}
    stats={}
    for name,vec in vectors.items():
        x=[vec[i] for i in purchase]
        booster=fit_tree(x,gains)
        numpy=apply_tree(booster,x)>0
        cfg={}
        if name in NARROW:
            cfg=pack_tree(booster)
            engine=Tree(api,booster)
            take=[]
            for row in x:
                q,b=engine.evaluate(row)
                check(abs(q)>51,"signed distance")
                take.append(b)
            engine.verify()
            check(take==numpy.astype(int).tolist(),"original tree decisions")
        else:
            take=numpy.astype(int).tolist()
        policies[name]=booster
        stats[name]=dict(orders=sum(take),value=sum(b*v for b,v in zip(take,gains,strict=True)),
                         range_info=cfg,nodes=sum(len(t) for t in booster["trees"]))
    folder.mkdir(mode=0o700)
    put(folder/"trees.json",dump(dict(policies=policies,threshold=cut)))
    return dict(inputs={k:digest(HERE/k) for k in INPUTS},available=len(gains),rows=len(data),state=state,
                price=1,exact=32,full_delta=sum(gains),credit=dict(Counter(gains)),threshold=cut,margin_delta=single,
                landscape=stats,policy=digest(folder/"trees.json"),supply=api.inventory["lock"])


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    try:
        print(json.dumps(fit(api,*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
    finally:
        api.close()
