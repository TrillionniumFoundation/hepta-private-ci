"""Stabilize open fixed-envelope problems without touching frozen transfer decisions."""
from pathlib import Path
import json
import time
import os

from mixture_level import (Level,Pairs,DESIGN,Book,Law,initialize,training_groups,torch,
                           linprog,np,DEN,read,check_sources,require,digest)


def realized(p,word):
    w,cap=p.settle(word/DEN)
    require(np.array_equal(word,w),"settlement")
    x=np.divide((p.amount*w)//DEN,p.amount,out=np.zeros(p.n),where=p.amount>0)
    require(np.max(abs(p.real(x)-cap))<2.e-8,"rounding")
    return x


def local(m,g,q,x,radius):
    p=m.p
    a=np.zeros((len(g)+len(p.b),p.n+1))
    a[:len(g),:-1]=-g*m.scale
    a[:len(g),-1]=1.
    a[len(g):,:-1]=p.A
    bounds=np.column_stack((np.maximum(0.,x-radius),np.minimum(1.,x+radius)))
    fit=linprog(np.r_[np.zeros(p.n),-1.],A_ub=a,b_ub=np.r_[q*m.scale,p.b],
                 bounds=np.vstack((bounds,[-np.inf,np.inf])),method="highs",
                 options=dict(dual_feasibility_tolerance=1.e-9,primal_feasibility_tolerance=1.e-9))
    require(fit.success,"local")
    return p.feasible(fit.x[:-1]),fit.x[-1]/m.scale,-fit.ineqlin.marginals[:len(g)]


def one(m,k,r):
    start=time.monotonic()
    p=m.p
    witness=np.asarray(r["witness"])
    center=realized(p,witness)
    upper,lower=r["upper"],r["lower"]
    require(abs(m.integer(witness,k)[0]-lower)<2.e-12,"previous witness")
    radius=.25
    x=center
    model=None
    trace=[]
    full=gains=0
    for i in range(240):
        v,g,q=m.supports(x,k)
        if model is None:
            model=g,q
        else:
            a,b=model
            keep=w>1.e-12
            keep[:len(v)]=True
            keep[-24:]=True
            idx=np.argsort(v,kind="stable")[:12]
            model=np.vstack((a[keep],g[idx])),np.r_[b[keep],q[idx]]
        if (i+1)%8==0:
            status,row=m.master(*model)
            require(status==0,"global")
            z,ub,price,w,_=row
            require(abs(ub-price)<1.e-8,"dual support")
            upper=min(upper,ub)
            full+=1
            trial=center+.2*(z-center)
            prediction=.2*(ub-lower)
        else:
            trial,b,w=local(m,*model,center,radius)
            prediction=b-lower
        pick=None
        for alpha in (1.,.45):
            word,_=p.settle((1.-alpha)*center+alpha*trial)
            amount=m.integer(word,k)[0]
            if pick is None or amount>pick[0]:
                pick=amount,word
            if amount>=lower+.55*prediction:
                break
        amount,word=pick
        gain=amount-lower
        if gain>1.e-14:
            lower=amount
            witness=word
            center=realized(p,witness)
            gains+=1
        if (i+1)%8!=0:
            ratio=gain/max(prediction,1.e-14)
            if ratio>=.6:
                radius=min(.8,radius*1.6)
            elif ratio<.08:
                radius=max(1.e-4,radius*.65)
        x=trial
        require(lower<=upper+1.e-9,"global price")
        done=upper-lower<=max(5.e-9,.02*upper)
        if done or i==0 or (i+1)%10==0 or i==239:
            trace.append([i+1,lower,upper,radius,full,gains])
        if done:
            break
    fixed,post=m.integer(witness,k)
    require(abs(fixed-lower)<2.e-12,"execution")
    return dict(parent=p.i,variant=k,trace=trace,upper=upper,lower=lower,gap=upper-lower,
                post=post,resolved=done,initial=[r["lower"],r["upper"]],
                words=witness.tolist(),seconds=time.monotonic()-start)


@torch.no_grad()
def run():
    files=("level-training.json","level_refine.py","LEVEL_REFINE.md","mixture_level.py","mixture.py",
           "two_pair.py","tree-cpu.json","provider-refinement.json")
    hashes={k:digest(k)for k in files}
    base=read(files[0])
    check_sources(base)
    net,panel,_=initialize(False)
    g=training_groups()
    book=Book(net,panel,Law(panel.tree))
    out=Path("level-refinement.json")
    require(not out.exists(),"new")
    t=time.monotonic()
    reports=[]
    for i,row in reversed(list(enumerate(base["reports"]))):
        todo=[k for k in row if not row[k]["resolved"]]
        if not todo:
            continue
        m=Level(Pairs(book,i),g)
        for k in todo:
            file=Path(os.environ["REFINE_PARTS"])/("level-"+str(i)+"-"+k+".json")
            if not file.exists():
                result=one(m,k,row[k])
                with file.open("x")as stream:
                    json.dump(dict(result=result,sources=hashes),stream,allow_nan=False)
            data=read(file)
            require(data["sources"]==hashes,"frozen")
            s=data["result"]
            reports.append(s)
            print(i,k,s["resolved"],s["trace"][-1],time.monotonic()-t,flush=True)
    require(len(reports)==31,"scope")
    with out.open("x")as stream:
        json.dump(dict(sources=hashes,reports=reports),stream,sort_keys=True,allow_nan=False,separators=(",",":"))


if __name__=="__main__":
    run()
