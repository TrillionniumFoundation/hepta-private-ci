"""Controlled expansion of the output family. Development only, after observing the original tests."""
from collections import Counter
from copy import deepcopy
from itertools import combinations
import json
import os
from pathlib import Path
import sys

from count_fit import fit_tree, apply_tree
from mixed_fit import pad, data
from mixed_source import HERE, check, digest, dump, put, pin, roles
from quarter_bare import mapped
from stack_live import Stack
from trace_source import rows
from trace_state import Tree, pack_tree
from trace_text import ONE, predict

PLAN="ee2ffd478d8f62f16379822e352028bbfdaf9d199d43c8a4316dcab2c6c2c89d"
GATE="a9b13f7979ce0938f2127001fc792b200f541c2875652518417e649ec29b4344"


def source(domain):
    check(digest(HERE/"RERANK_PLAN.md")==PLAN,"plan")
    ref=HERE/f"mixed_{domain}_a.json"
    meta=json.loads(ref.read_bytes())
    check(all(digest(HERE/k)==d for k,d in meta["code"].items()),"text reader")
    return ref,meta


def actions(labels,values,baseline,text,guard):
    width=len(labels)
    rank=sorted(range(width),key=lambda i:(-values[i],i))
    old=frozenset(labels.index(key) for key in baseline)
    book=1<<labels.index("BookRestaurant") if "BookRestaurant" in labels else 0
    a=sum(1<<j for j in old)
    if len(old)>1:
        check(guard(a,a,book)==3,"keep")
        return
    sets={old:0}
    for k in range(5):
        for ranks in combinations(range(k+2),k):
            candidate=frozenset(rank[i] for i in ranks)
            sets.setdefault(candidate,0 if k==0 else ranks[-1]+1-k)
    for c,g in sets.items():
        y=sum(1<<i for i in c)
        valid=guard(a,y,book)
        check(valid==int(not (book&y&~a))+2*(len(c)>1),"predicate")
        if not valid&1:
            continue
        missing=next(i for i in rank if i not in c)
        f=[len(c),len(old),min((values[i] for i in c),default=ONE),values[missing],
           sum(values[i] for i in c),*(values[i] for i in rank[:3]),y,missing,rank[0],rank[1],
           len(text),int(" and " in text.casefold()),g]
        yield tuple(sorted(labels[i] for i in c)),g,f


def fit(api,guard,folder,domain,target):
    ref,meta=source(domain)
    header=HERE/f"mixed_{domain}_train.json"
    doc=json.loads(header.read_bytes())
    root=folder/domain
    check(digest(header)==meta["training"] and all(digest(root/"train"/k/"items")==doc[k]
          for k in ("free","judge")),"train split")
    vocab=meta["model"]["vocabulary"]
    words=[s for _,s in rows(root/"train/free/items")]
    keys=[tuple(t) for _,t in rows(root/"train/judge/items")]
    flags=roles(words)
    query=[s for s,i in zip(words,flags,strict=True) if i]
    gold=[k for k,i in zip(keys,flags,strict=True) if i]
    check(len(query)==meta["sizes"]["A"],"A role")
    base,probs=predict(root/"fit",meta["model"],"free",data(query),[[]]*len(query))
    design={"exact":([],[]),"pair":([],[])}
    eligible=0
    for text,t,b,v in zip(query,gold,base,probs,strict=True):
        eligible+=int(len(b)<2)
        for candidate,_,x in actions(vocab,v,b,text,guard):
            value=int(candidate==t)
            design["exact"][0].append(x)
            design["exact"][1].append(value)
            if candidate!=tuple(b):
                design["pair"][0].append(x)
                design["pair"][1].append(value-int(tuple(b)==t))
    target.mkdir(mode=0o700)
    report={}
    for name,(features,values) in design.items():
        raw=fit_tree(features,values)
        q=deepcopy(raw)
        repeated=pad(q)
        info=pack_tree(q)
        reference=apply_tree(raw,features)
        engine=Tree(api,q)
        gap=0
        changed=0
        for row,real in zip(features,reference,strict=True):
            fixed,flag=engine.evaluate(row)
            gap=max(gap,float(abs(real-info["factor"]*fixed/(1<<64))))
            changed+=int(int(real>0)!=flag)
        engine.verify()
        check(gap<1e-11,"fit verification")
        path=target/(name+".json")
        put(path,dump(dict(tree=q,original=raw)))
        report[name]=dict(filename=digest(path),rows=len(features),labels=dict(Counter(values)),
                          scale=info,sign_changes=changed,maximum=gap,padded=repeated)
    return dict(code=digest(Path(__file__)),domain=domain,A=len(query),original=digest(ref),eligible=eligible,
                plan=PLAN,gate=GATE,library=api.lock,heads=report)


if __name__=="__main__":
    api=Stack(Path(sys.argv[1]))
    fds=[]
    try:
        guard=mapped(Path(sys.argv[2]),GATE,"mixed",fds)["set_wide"]
        value=fit(api,guard,Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5]))
        print(json.dumps(value,sort_keys=True,indent=2))
    finally:
        api.close()
        for fd in fds:
            os.close(fd)
