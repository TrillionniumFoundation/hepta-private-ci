"""Recover the eight test action streams and each deletion with alternative algebra."""
from collections import Counter
from fractions import Fraction
from math import comb
from pathlib import Path
import sys

import numpy as np

from massive_data import checked
from massive_panel import digest,require
from wide_replay import recover
from wide_source import pin

SOURCE="217f22e9bf50defabd79ced13eccb82d4a16651f29feac16912913236157c694"
RESULT="d1e64d7768672b64f615c7327a71be7688ea40c2d427911065b71e29cf95db2e"


def scale(a):
    return a/np.sqrt(np.einsum("ij,ij->i",a,a))[:,None]


def center(raw,p,z):
    mu=np.add.reduce(raw,axis=0)/len(raw)
    return tuple(scale(a-mu) for a in (raw,p,z))


def invert(a,b,reg):
    # Eigenvectors of an explicit residual covariance, no class mean downdate.
    eigen,basis=np.linalg.eigh(a.T@a)
    require(eigen.min()>-1.e-10,"positive semidefinite")
    return (b@basis/(eigen+reg))@basis.T


def act(u,y,p,x,variant="within"):
    counts=np.bincount(y,minlength=len(p))
    sums=np.array([np.sum(u[y==j],axis=0) for j in range(len(p))])
    if variant=="contrast":
        # Fixed t = 0 means every training target has the same uniform residual.
        w=p+1.5*invert(u,sums-u.sum(axis=0)/len(p),.5)
    else:
        means=sums/np.maximum(counts[:,None],1)
        a=u-means[y] if variant=="within" else u
        w=scale(invert(a,sums+.5*p,1.))
    def predict(weights):
        return np.argmax(x@weights.T-1e-10*np.arange(len(p)),axis=1)
    base,next_action=predict(p),predict(w)
    return np.where((counts[base]==0)|(counts[next_action]==0),base,next_action)


def outcome(truth,keep,actions):
    right={k:set(int(i) for i in np.flatnonzero(keep&(truth==a))) for k,a in actions.items()}
    main=right["pooled"]
    detail={}
    for name,hit in right.items():
        if name=="pooled":
            continue
        change=Counter(int(truth[i]) for i in main-hit)
        change.subtract(int(truth[i]) for i in hit-main)
        vec=[change[i] for i in range(len(set(truth)))]
        w,l=sum(x>0 for x in vec),sum(x<0 for x in vec)
        tail=Fraction(sum(comb(w+l,i) for i in range(l+1)),1<<(w+l))
        detail[name]=dict(wins=w,losses=l,ties=len(vec)-w-l,tail=str(tail),cluster_gain=vec,
                          net=len(main)-len(hit),saved=len(main-hit),lost=len(hit-main))
    yes=len(main)>len(right["bp"]) and 120*Fraction(detail["bp"]["tail"])<=1
    yes=yes and len(main)>=max(len(right[i]) for i in ("prior","fixed","quadratic"))
    return dict(count=int(keep.sum()),hits={k:len(v) for k,v in right.items()},effects=detail,passed=yes)


def run(folder,result):
    src=checked(folder/"pooled_source.json",SOURCE)["data"]
    doc=checked(result,RESULT)
    cfg=doc["parameters"]
    require(cfg==dict(pooled=["within",1.,.5],contrast=[0.,.5,1.],
                      bp=[0,16,16],edit=[.5,.5,0.]),"frozen settings")
    for tag in ("c","d"):
        with np.load(folder/(tag+".npz"),allow_pickle=False) as a:
            q={x:a[x] for x in a.files}
        require(all(pin(q[k])==src[tag][k]["hash"] for k in ("x","p","z"))
                and all(digest(q[k].tolist())==src[tag][k] for k in ("test","train","keep")),"source")
        for n in (2,5,10):
            key=tag+str(n)
            r=doc["cases"][key]
            seen=Counter()
            select=[]
            for j in q["train"]:
                seen[j]+=1
                select.append(seen[j]<=n)
            require(digest(select)==r["support"],"support")
            raw,y=q["x"][select],q["train"][select]
            u,p,x=center(raw,q["p"],q["z"])
            a=recover(u,y,p,x,cfg)
            a["quadratic"]=a.pop("edit")
            for label,algorithm in (("pooled","within"),("global_scatter","all"),("contrast","contrast")):
                a[label]=act(u,y,p,x,algorithm)
            require(r["actions"]=={k:digest(v.tolist()) for k,v in a.items()},"actions")
            require(r["first"]=={k:digest(a[k][:256].tolist()) for k in ("pooled","bp")},"prefix")
            for part,m in (("all",np.full(len(x),True)),("clean",q["keep"])):
                require(outcome(q["test"],m,a)==r["scores"][part],"outcome")
            for i,drop in enumerate(r["partitions"]["drops"]):
                take=np.ones(len(y),bool)
                take[i::4]=False
                fixed=act(u[take],y[take],p,x)
                v,h,z=center(raw[take],q["p"],q["z"])
                rebuilt=act(v,y[take],h,z)
                require(digest(fixed.tolist())==drop["fixed"] and
                        digest(rebuilt.tolist())==drop["rebuilt"] and
                        int((fixed!=rebuilt).sum())==drop["changed_after_recentering"],"deletion")
            print(key,len(y),len(x),"eight arms, four deletions OK",flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
