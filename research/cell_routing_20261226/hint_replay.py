"""Reconstruct predictions with explicit pairs, eigensolves and exhaustive gate search."""
from collections import Counter
from fractions import Fraction
from math import comb,fsum
from pathlib import Path
import sys

import numpy as np

from massive_data import checked
from massive_panel import body,digest,require
from pooled_replay import act,center,scale
from wide_replay import recover
from wide_source import pin

SOURCE="d6545ac3a114d36bc34b82bf6dc98989fd2ba23b63d79106234a4381c9d809bb"
SCORES="ec1525d14bfeddc0b1d21d0bb64dce552c8d6a71648a1c3867390597edc9322b"
TIMES="358f475f0c50da79cd1313e8f207ff31fad155d3582ce4a9c01305d607d5d47b"


def models(u,y,p,x):
    k,d=p.shape
    by=[u[y==c] for c in range(k)]
    require(min(map(len,by))>0 and len(y)>k and d>1,"training classes")
    pairs=[]
    for v in by:
        if len(v)>1:
            pairs.append(float((v@v.T)[np.triu_indices(len(v),1)].mean()))
    r=min(1.,max(0.,fsum(pairs)/len(pairs)))
    a=min(1.,max(0.,fsum((row@v.T).mean() for row,v in zip(p,by,strict=True))/k))
    beta=(a-a*r)/max(1/d,r-a**2)
    residual=np.vstack([v-v.mean(axis=0) for v in by])
    eig,basis=np.linalg.eigh(residual.T@residual)
    require(eig.min()>=-1e-10,"negative scatter")
    t=fsum(eig)
    z=fsum(eig**2)
    den=(len(y)-k+1-2/d)*(z-t*t/d)
    rho=1. if den<=0 or t<=1e-12 else min(1.,(z-2*z/d+t*t)/den)
    diag=(1-rho)*eig+rho*t/d if t>1e-12 else np.ones(d)
    sums=np.array([v.sum(axis=0) for v in by])
    actions={}
    for key,b,h in (("adaptive",beta,diag),("name_only",beta,1+eig),("cov_only",.5,diag)):
        w=scale(((sums+b*p)@basis/h)@basis.T)
        actions[key]=np.argmax(x@w.T-1e-10*np.arange(k),axis=1)
    actions["pooled"]=act(u,y,p,x)
    other=recover(u,y,p,x,dict(bp=[0,16,16],edit=[.5,.5,0.]))
    actions.update({k:other[k] for k in ("fixed","bp","prior")})
    return actions,dict(r=r,a=a,beta=beta,rho=rho)


def gate(raw,y,groups,z):
    n=len(y)
    u=raw/np.linalg.norm(raw,axis=1,keepdims=True)
    dots=u@u.T
    known=[]
    pseudo=[]
    for j,row in enumerate(dots):
        mask=groups!=groups[j]
        require(np.any(mask&(y!=y[j])),"no eligible negatives")
        known.append(row[mask].max())
        pseudo.append(row[mask&(y!=y[j])].max())
    k,o=map(np.asarray,(known,pseudo))
    ranked=[]
    for t in set(known+pseudo):
        hit=int(np.count_nonzero(k>=t))
        yes=int(np.count_nonzero(o<t))
        if hit*5>=4*n:
            ranked.append((hit+yes,yes,float(t)))
    total,yes,t=max(ranked)
    test=z/np.linalg.norm(z,axis=1,keepdims=True)
    return (test@u.T>=t).any(axis=1),dict(train=n,accepted=total-yes,rejected=yes,threshold=t)


def assess(y,keep,served,actions,k):
    selected=set(np.flatnonzero(keep))
    valid={i for i in selected if y[i]>=0}
    unknown=selected-valid
    called=set(np.flatnonzero(served))
    answered=valid&called
    yes=len(answered)
    reject=len(unknown-called)
    i,o=len(valid),len(unknown)
    require(i*o>0,"empty split")
    arms={}
    right={}
    for name,pred in actions.items():
        hit={j for j in valid if pred[j]==y[j]}
        right[name]=hit&answered
        h=len(right[name])
        arms[name]=dict(correct=h,wrong=yes-h,closed=len(hit),
                        balanced=str(Fraction(h*o+reject*i,2*i*o)))
    win=right["adaptive"]-right["bp"]
    lose=right["bp"]-right["adaptive"]
    delta=Counter(int(y[j]) for j in win)
    delta.subtract(int(y[j]) for j in lose)
    v=[delta[j] for j in range(k)]
    w,l=sum(c>0 for c in v),sum(c<0 for c in v)
    p=Fraction(sum(comb(w+l,j) for j in range(l+1)),1<<(w+l))
    g=dict(delta=v,net=len(win)-len(lose),wins=w,losses=l,tail=str(p),
           saved=len(win),lost=len(lose))
    a=arms["adaptive"]
    ok=(len(win)>len(lose) and p*60<=1 and a["correct"]*o+reject*i>i*o
        and all(a["correct"]>=len(right[t]) for t in ["fixed","pooled","prior"])
        and a["closed"]>=arms["bp"]["closed"])
    panel=dict(inside=i,outside=o,answered=yes,missed=i-yes,refused=reject,
               false_calls=len(unknown&called),arms=arms,gain=g,passed=ok)
    # Exact decomposition. Rejected rows can hide either useful or wrong choices.
    parts={m:dict(useful_rejected=h["closed"]-h["correct"],
                  errors_prevented=i-yes-h["closed"]+h["correct"])
           for m,h in arms.items() if m in ("adaptive","bp")}
    require(all(min(r.values())>=0 and sum(r.values())==i-yes for r in parts.values()),"ledger")
    return panel,parts


def clock(t,expected):
    require(t["actions"]==expected and len(t["shared"])==2
            and all(type(v)==int and v>0 for v in t["shared"]),"timer actions")
    recovered={}
    for method in ("adaptive","bp"):
        v=t["samples"][method]
        require(len(v)==20 and all(type(a)==type(b)==int and 0<a<b for a,b in v),"duration")
        recovered[method]=[sum(sorted(q)[9:11])/2 for q in zip(*v,strict=True)]
    require(t["medians"]==recovered,"timer summary")
    return all(a<b for a,b in zip(recovered["adaptive"],recovered["bp"],strict=True))


def domain(q,r,t):
    u,p,x=center(q["x"],q["p"],q["z"])
    actions,info=models(u,q["y"],p,x)
    require(set(info)==set(r["parameters"]) and
            all(abs(v-r["parameters"][k])<1e-12 for k,v in info.items()),"parameters")
    require({k:digest(v.tolist()) for k,v in actions.items()}==r["actions"],"actions")
    passed,config=gate(q["x"],q["y"],q["group"],q["z"])
    require(config==r["detector"] and digest(passed.tolist())==r["served"],"gate")
    parts={}
    panels={}
    for name,mask in (("all",np.ones(len(x),bool)),("unique",q["keep"])):
        panels[name],parts[name]=assess(q["test"],mask,passed,actions,len(p))
    ok=all(panel["passed"] for panel in panels.values())
    require(panels==r["panels"] and r["quality"] is ok,"outcome")
    faster=clock(t,r["actions"])
    return dict(quality=ok,clock=faster,joint=ok and faster,rejections=parts)


def run(folder,scores,times):
    meta=checked(folder/"hint_source.json",SOURCE)["data"]
    r=checked(scores,SCORES)
    t=checked(times,TIMES)
    require(r["source"]==t["source"]==SOURCE and set(r["cases"])==set(t["cases"])==set(meta),
            "inventory")
    result={}
    for label,item in meta.items():
        with np.load(folder/(label+".npz"),allow_pickle=False) as f:
            q={k:f[k] for k in f.files}
        require(all(pin(q[n])==item["features"][n]["vectors"] for n in ("x","p","z"))
                and all(digest(q[n].tolist())==item["labels"][n]
                        for n in ("y","group","keep","test")),"source")
        result[label]=domain(q,r["cases"][label],t["cases"][label])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
