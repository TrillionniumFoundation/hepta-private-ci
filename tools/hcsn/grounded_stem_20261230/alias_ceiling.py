"""Exact partition ceiling and independent reprojection of all external lexical scores."""
from fractions import Fraction
import json
import sys
from pathlib import Path
import numpy as np
from scipy.sparse.csgraph import connected_components
from . import alias_transfer as at
from .scale_replay import require


def partitions(n):
    if n==0:
        yield ()
        return
    for left in partitions(n-1):
        for j in range(2+max(left,default=-1)):
            yield left+(j,)


def boundary(target):
    require(target.ndim==2 and target.dtype==np.bool_ and np.array_equal(target,target.T)
            and not target.diagonal().any(),"expected simple graph")
    k,ids=connected_components(target,directed=False)
    profile={0:0}
    nrows=0
    parts=[]
    for j in range(k):
        p=np.flatnonzero(ids==j)
        if len(p)<2:
            continue
        require(len(p)<=9,"exhaustive component too large")
        t=target[np.ix_(p,p)]
        choices={}
        rows=count=0
        for x in partitions(len(p)):
            count+=1
            g=np.equal.outer(x,x)
            np.fill_diagonal(g,False)
            a=int((t&g).sum())//2
            b=int((~t&g).sum())//2
            choices[a]=min(b,choices.get(a,b))
            rows=max(rows,int((g==t).all(axis=1).sum()))
        new={}
        for tp,fp in profile.items():
            for a,b in choices.items():
                new[tp+a]=min(fp+b,new.get(tp+a,fp+b))
        profile=new
        nrows+=rows
        parts.append(dict(size=len(p),edges=int(t.sum())//2,partitions=count,exact_rows=rows,
            triples=int(np.triu((t.astype(int)@t.astype(int))*(~t),1).sum())))
    edges=int(target.sum())//2
    best=max(profile,key=lambda a:Fraction(2*a,max(1,edges+a+profile[a])))
    return dict(active_components=len(parts),active_nodes=int(target.any(1).sum()),
        target_pairs=edges,missing_end_triples=sum(p["triples"] for p in parts),
        positive_exact_max=nrows,min_pair_edits=min(edges-a+b for a,b in profile.items()),
        max_f1_tp=best,max_f1_fp=profile[best],max_f1=2*best/max(1,edges+best+profile[best]),
        by_component=parts,min_fp_per_tp=dict(sorted(profile.items())))


def data(archive):
    pinned=json.loads((at.HERE/"alias_transfer_results.json").read_bytes())
    require(at.manifest()==pinned["freeze"],"wrong freeze")
    log=json.loads((at.HERE/"alias_results.json").read_bytes())
    vocab=log["training"][-1]["weights"]["vocabulary"]
    t,c,raw=at.wordnet(archive,vocab)
    require(raw==pinned["reference"],"reference changed")
    n=len(vocab)
    rowsets=[np.arange(n)]
    for step in log["training"]:
        ids=step["weights"]["row_ids"]
        rowsets.append(np.r_[ids,np.arange(len(ids),n)])
    masks={}
    for j,r in enumerate(rowsets):
        masks[f"g{j}"]=np.equal.outer(r,r)&~np.eye(n,dtype=bool)
    masks["symbolic"]=masks["g4"]
    masks["all"]=~np.eye(n,dtype=bool)
    points=np.array([int(at.digest(("alias-transfer.v1/"+v).encode())[:8],16)%201-100 for v in vocab])
    changed=points.copy()
    changed[0]+=317
    values=[{k:(v@x).tolist() for k,v in masks.items()} for x in (points,changed,points)]
    require(at.digest(json.dumps(values,sort_keys=True).encode())==pinned["office"]["receipt"],"workbook values")
    require(at.digest(b"".join(v.tobytes() for v in masks.values())+
            json.dumps(values[0]).encode())==pinned["sealed_predictions"],"prediction seal")
    require(at.assess(masks,values[0],points,t,c)==pinned["scores"],"score report")
    return t,c,masks,points


if __name__=="__main__":
    print(json.dumps(boundary(data(Path(sys.argv[1]))[0]),indent=2))
