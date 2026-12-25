"""Tighten global conservative gaps using a local cutting model. Keep the old evaluations."""
import json
from pathlib import Path
import os
import time

from provider import (torch,read,check_sources,require,digest,initialize,Book,Law,DEN,training_groups,
                      np,sparse,linprog,Purchase,Partnership,candidate,codes)


def coordinates(m,u):
    a=m.market
    p=m.p
    word=np.array(u["words"])
    w,cap=p.settle(word/DEN)
    require(np.array_equal(w,word),"word")
    used=(word*p.amount)//DEN
    x=np.divide(used,p.amount,out=np.zeros(p.n),where=p.amount>0)
    z=np.array(u["purchase"])/m.prices
    require(np.max(abs(p.real(x)-cap))<2.e-8 and
            np.min((cap-np.array(u["purchase"])[a.at]))>=0,"integer reconstruction")
    return np.r_[x,z.ravel()]


def localized(m,g,q,x,scale,rad):
    a=m.market
    p=m.p
    n=g.shape[1]
    extra=sparse.bmat([[sparse.csr_matrix(p.A),sparse.csr_matrix((len(p.A),m.z+1))],
                       [-a.H,sparse.eye(m.z,m.z+1)]],format="csr")
    mat=sparse.vstack((sparse.csr_matrix(np.column_stack((-g*1.e5,np.ones(len(g))))),extra),format="csr")
    bounds=np.column_stack((np.maximum(0.,x-rad*scale),np.minimum(1.,x+rad*scale)))
    r=linprog(np.r_[np.zeros(n),-1.],A_ub=mat,b_ub=np.r_[q*1.e5,p.b,a.offset],method="highs",
              bounds=np.vstack((bounds,[-np.inf,np.inf])),
              options=dict(dual_feasibility_tolerance=1.e-9,primal_feasibility_tolerance=1.e-9))
    require(r.success,"local master")
    z=np.clip(r.x[:-1],0.,1.)
    z[:p.n]=p.feasible(z[:p.n])
    z[p.n:]=np.minimum(z[p.n:],np.maximum(0.,a.offset+a.H@z[:p.n]))
    return z,r.x[-1]/1.e5,-r.ineqlin.marginals[:len(g)]


def optimize(m,r,limit=240):
    a=m.market
    p=m.p
    witness=r["witness"]
    x=coordinates(m,witness)
    require(abs(m.cuts(x,True)[0].min()-r["lower"])<2.e-12,"warm start")
    upper=r["upper"]
    lower=r["lower"]
    dimensions=np.r_[np.ones(p.n),np.maximum(0.,a.offset+a.H.maximum(0.).toarray().sum(1))]
    model=None
    center=x.copy()
    radius=.25
    full=0
    gains=0
    trace=[]
    before=time.monotonic()
    for i in range(limit):
        v,g,q=m.cuts(x,True)
        if model is None:
            model=g,q
        else:
            old,h=model
            # Active cuts and an initial support for each individual constraint are retained.
            keep=w>1.e-12
            keep[:len(v)]=True
            keep[-32:]=True
            idx=np.argsort(v,kind="stable")[:16]
            model=np.vstack((old[keep],g[idx])),np.r_[h[keep],q[idx]]
        if (i+1)%14==0:
            status,u=m.solve_cuts(*model,True)
            require(status==0,"global master")
            z,up,w=u
            full+=1
            upper=min(upper,up)
            trial=center+.2*(z-center)
            prediction=.2*(up-lower)
        else:
            trial,b,w=localized(m,*model,center,dimensions,radius)
            prediction=b-lower
        win=None
        for alpha in (1.,.45):
            d=(1.-alpha)*center+alpha*trial
            s=m.settle(d,True)
            val=float(m.prices_at(*a.payoff(a.state(s[1],s[2])))[0].min())
            if win is None or val>win[0]:
                win=(val,s,alpha)
            if val>=lower+.55*prediction:
                break
        val,s,alpha=win
        improved=val-lower
        if improved>1.e-14:
            witness=candidate(m,*s)
            center=coordinates(m,witness)
            gains+=1
            lower=val
        if (i+1)%14!=0:
            rho=improved/max(1.e-14,prediction)
            if rho>=.6:
                radius=min(.8,radius*1.6)
            elif rho<.08:
                radius=max(1.e-4,radius*.65)
        # A rejected trial still supplies a valid global support.
        x=trial
        require(lower<=upper+1.e-9,"bracket")
        done=upper-lower<max(2.e-9,.01*upper)
        if done or i==0 or (i+1)%10==0 or i+1==limit:
            trace.append([i+1,lower,upper,radius,full,gains])
            print(p.i,trace[-1],round(time.monotonic()-before,2),flush=True)
        if done:
            break
    word=np.array(witness["words"])
    _,cap=p.settle(word/DEN)
    part=np.asarray(witness["purchase"])[a.at]
    a.audit(cap,part)
    fixed,post=m.reprice(cap,part)
    require(abs(fixed-lower)<2.e-12,"execution")
    return dict(parent=p.i,trace=trace,upper=upper,lower=lower,gap=upper-lower,
                post=post,resolved=done,initial=[r["lower"],r["upper"]],
                words=word.tolist(),purchase=witness["purchase"],seconds=time.monotonic()-before)


@torch.no_grad()
def run():
    start=time.monotonic()
    files=("provider-training.json","provider.py","PROVIDER_REFINE.md","provider_refine.py",
           "mixture.py","two_pair.py","tree-cpu.json")
    hashes={k:digest(k) for k in files}
    ref=read(files[0])
    check_sources(ref)
    net,panel,_=initialize(False)
    g=training_groups()
    book=Book(net,panel,Law(panel.tree))
    require(codes(panel)==ref["codes"],"signals")
    out=Path("provider-refinement.json")
    require(not out.exists(),"new study")
    parts=Path(os.environ["REFINE_PARTS"])
    table=[]
    for i in (13,15,9,23,21,19,11):
        r=ref["reports"][i//2]
        require(r["parent"]==i and r["joint"]["gap"]>=max(2.e-9,.01*r["joint"]["upper"]),"scope")
        path=parts/("provider-"+str(i)+".json")
        if not path.exists():
            m=Partnership(Purchase(book,i),g)
            one=optimize(m,r["joint"])
            with path.open("x") as stream:
                json.dump(dict(sources=hashes,result=one),stream,allow_nan=False)
        row=read(path)
        require(row["sources"]==hashes and row["result"]["parent"]==i,"partial")
        table.append(row["result"])
    with out.open("x")as stream:
        json.dump(dict(sources=hashes,reports=table,seconds=time.monotonic()-start),stream,
                  sort_keys=True,allow_nan=False,separators=(",",":"))


if __name__=="__main__":
    run()
