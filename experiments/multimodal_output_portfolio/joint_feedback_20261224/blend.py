"""Joint entropic CE, simplex donors, weak-head supergradients, integer error receipts."""
from pathlib import Path
import json
import math
import sys
import time

import numpy as np
from scipy.optimize import minimize,linprog
from scipy.special import softmax,logsumexp
from offer import ce,check,digest,gross

Q=1<<24
SPAN=(255,65535,255)
SETS=dict(copy=[0],whole=[0,1,2,3,4],holes=[0,5,6,7,8],signal=[0,9,10],
          combined=[0,9,10,5,6,7,8])
FEES=np.array([33,45,45])/256.


def weights(x):
    w=np.maximum(x,0.)
    check(np.isfinite(w).all() and w.sum(1).min()>0.,"simplex")
    return w/w.sum(1,keepdims=True)


def tickets(w):
    a=np.floor(w*Q).astype(np.int64)
    for x,b in zip(w,a,strict=True):
        k=Q-int(b.sum())
        check(0<=k<=len(x),"remainder")
        b[np.argsort(b-x*Q,kind="stable")[:k]]+=1
    check(np.all(a.sum(1)==Q) and np.max(abs(a-w*Q))<=1.000001,"tickets")
    return a


def errors(x,y,p):
    # Integer divide with a nonnegative remainder, even for negative residuals.
    v,r=np.divmod(x@y,Q)
    tie=r==Q//2
    v+=((r>Q//2)|(tie&(((v+p)&1)==1))).astype(np.int64)
    return v,int(tie.sum())


def receipt(table,idx,scope,t,units):
    q=np.empty((len(idx),4))
    q[:,0]=table["text"][idx,t]
    ties=0
    for h,s in enumerate(SPAN):
        for i,j in enumerate(idx):
            e=table[f"d{h+1}_{j}"][scope].astype(np.int64)
            p=table[f"p{h+1}_{j}"]
            v,n=errors(units[h],e,p)
            ties+=n
            q[i,h+1]=1.-int(v@v)/(s*s*len(p))
    return q,ties


class Panel:
    def __init__(self,table,idx,scope):
        self.n=n=len(idx)
        self.d=d=len(scope)
        self.txt=table["text"][idx].T
        self.bank=[]
        self.M=np.zeros((n,3,d,d))
        for h,s in enumerate(SPAN):
            r=[]
            for i,j in enumerate(idx):
                a=table[f"d{h+1}_{j}"][scope].astype(np.int64)
                self.M[i,h]=(a@a.T)/(s*s*a.shape[1])
                r.append(a)
            self.bank.append(np.stack(r))

    def marks(self,w,t):
        g=-2.*np.einsum("nhij,hj->nhi",self.M,w)
        z=1.+.5*np.einsum("nhi,hi->nh",g,w)
        return np.column_stack((self.txt[t],z)),g

    def quote(self,w,t):
        q,g=self.marks(w,t)
        v=gross(q)-FEES[t]
        pi=softmax(-v)
        low=q.min(1)
        n,d=self.n,self.d
        # A hit on any tied head supports the min. A convex combination on
        # arbitrary heads also works if its value slack is paid in full.
        a=np.zeros((3,d))
        B=np.zeros((3,d,n,4))
        rounding=np.zeros((n,4))
        for h,(r,s) in enumerate(zip(self.bank,SPAN,strict=True)):
            grad=g[:,h]
            change=(grad-(grad@w[h])[:,None])*pi[:,None]
            a[h]=change.sum(0)/8.
            B[h,:,:,h+1]=change.T*.5
            moving=r.max(1)!=r.min(1)
            e=np.einsum("ndk,d->nk",r,w[h])
            rounding[:,h+1]=(np.abs(e)*moving).mean(1)/(s*s)
        extra=.5*pi[:,None]*(q-low[:,None])
        C=B.reshape(3*d,4*n)
        upper=np.column_stack((C,-np.repeat(np.eye(3),d,axis=0)))
        eq=np.column_stack((np.repeat(np.eye(n),4,axis=1),np.zeros((n,3))))
        res=linprog(np.r_[extra.ravel(),np.ones(3)],A_ub=upper,b_ub=-a.ravel(),
                    A_eq=eq,b_eq=np.ones(n),bounds=[(0.,1.)]*(4*n)+[(None,None)]*3,
                    method="highs",options={"dual_feasibility_tolerance":1.e-10,
                                              "primal_feasibility_tolerance":1.e-10})
        check(res.success,"support LP")
        beta=weights(res.x[:4*n].reshape(n,4))
        gap=(a+(C@beta.ravel()).reshape(3,d)).max(1).sum()+(extra*beta).sum()
        bound=float((pi[:,None]*(.125+.5*beta)*rounding).sum())
        check(gap>=-1.e-11 and bound>=0.,"upper")
        return dict(ce=ce(v),gap=float(max(gap,0.)),rounding=bound)

    def solve(self,t):
        n,d=self.n,self.d
        w=np.zeros((3,d))
        w[:,0]=1.
        def both(y):
            q,g=self.marks(y[:3*d].reshape(3,d),t)
            value=q.sum(1)*.125+y[3*d:]*.5-FEES[t]
            return q,g,value
        def objective(y):
            _,g,v=both(y)
            p=softmax(-v)
            grad=np.einsum("i,ihd->hd",p,g)*.125
            return 200*(logsumexp(-v)-math.log(n)),-200*np.r_[grad.ravel(),.5*p]
        def limits(y):
            return (both(y)[0]-y[3*d:,None]).ravel()
        def jac(y):
            g=both(y)[1]
            a=np.zeros((n,4,3,d))
            for h in range(3):
                a[:,h+1,h]=g[:,h]
            return np.column_stack((a.reshape(n*4,3*d),-np.repeat(np.eye(n),4,axis=0)))
        E=np.column_stack((np.repeat(np.eye(3),d,axis=1),np.zeros((3,n))))
        best=(ce(gross(self.marks(w,t)[0])-FEES[t]),w)
        status=[]
        if d>1:
            for start in (w,np.full_like(w,1./d)):
                y=np.r_[start.ravel(),self.marks(start,t)[0].min(1)]
                res=minimize(objective,y,jac=True,method="SLSQP",bounds=[(0.,1.)]*len(y),
                             constraints=[dict(type="eq",fun=lambda z:E@z-1.,jac=lambda z:E),
                                          dict(type="ineq",fun=limits,jac=jac)],
                             options={"ftol":1.e-13,"maxiter":240})
                z=weights(res.x[:3*d].reshape(3,d))
                v=ce(gross(self.marks(z,t)[0])-FEES[t])
                status.append(int(res.status))
                if v>best[0]:
                    best=v,z
        w=best[1]
        row=self.quote(w,t)
        return dict(**row,t=t,w=w.tolist(),units=tickets(w).tolist(),status=status)


def diff(x,y):
    z=x-y
    omit=[ce(np.delete(x,i))-ce(np.delete(y,i))for i in range(len(z))]
    return dict(delta=ce(x)-ce(y),wins=int((z>1.e-12).sum()),losses=int((z< -1.e-12).sum()),
                worst=float(z.min()),best=float(z.max()),omission=[min(omit),max(omit)])


def read(path):
    return json.loads(path.read_bytes())


def run(store,phase):
    tm=time.monotonic()
    path=store/("blend-"+phase+".json")
    train=phase=="training"
    check(not path.exists() and phase in ("training","evaluation"),"fresh")
    names=["BLEND.md","blend.py","offer.py","blend_bank.py","blend-bank-"+phase+".json",
           "offer-"+phase+".json","offer-training.json"]
    ref=read(store/names[5])
    meta=read(store/names[4])
    data=store/("blend-bank-"+phase+".npz")
    check(digest(data)==meta["cache"] and all(digest(store/k)==v for k,v in meta["sources"].items()),"cache")
    with np.load(data,allow_pickle=False) as z:
        table={k:z[k] for k in z.files}
    high=table["rate"]>read(store/"offer-training.json")["thresholds"]["rate"]
    plans={}
    if not train:
        names.append("blend-training.json")
        b=read(store/names[-1])
        check(all(digest(store/k)==v for k,v in b["sources"].items()),"lock")
        plans=b["plans"]
    actual={}
    scores={}
    for name,scope in SETS.items():
        for stage in ("fixed","both"):
            key=name+"_"+stage
            groups=[np.flatnonzero(~high),np.flatnonzero(high)] if stage=="both" else [np.arange(8)]
            q=np.zeros((8,4))
            v0,v1,cost,used=np.zeros((4,8))
            count=0
            for i,idx in enumerate(groups):
                p=key+"_"+str(i)
                check(len(idx)>0,"cell")
                panel=Panel(table,idx,scope)
                if train:
                    rows=[panel.solve(t)for t in range(3)]
                    top=max(rows,key=lambda r:r["ce"])
                    plans[p]=dict(n=len(idx),t=top["t"],choices=rows)
                plan=plans[p]
                t=plan["t"]
                x=plan["choices"][t]
                w=np.asarray(x["w"])
                u=np.asarray(x["units"],np.int64)
                check(np.array_equal(tickets(w),u),"round")
                v0[idx]=gross(panel.marks(w,t)[0])-FEES[t]
                v1[idx]=gross(panel.marks(u/Q,t)[0])-FEES[t]
                q[idx],n=receipt(table,idx,scope,t,u)
                count+=n
                cost[idx]=FEES[t]
                used[idx]=any(a.sum()>0 and 1<=k<=8 for k,a in zip(scope,u.T,strict=True))
            actual[key]=r=gross(q)-cost
            charge=np.exp(-r[used>0]).sum()
            base=("signal_" if name=="combined" else "copy_")+stage
            fee=None
            if charge>0:
                a=(np.exp(-actual[base]).sum()-np.exp(-r[used==0]).sum())/charge
                fee=math.log(a) if a>0. else None
            scores[key]=dict(relaxed=ce(v0),q24=ce(v1),actual=ce(r),quality=q.mean(0).tolist(),
                             mean=float(r.mean()),ties=count,fee=float(cost.mean()),
                             activated=int(used.sum()),break_even=fee)
            if name=="copy":
                prior=ref["scores"]["dictionary/budget/"+stage]
                check(abs(ce(r)-prior["budget"])<1.e-12 and
                      np.allclose(q.mean(0),prior["quality"],rtol=0,atol=1.e-12),"old")
            print(key,ce(v0),ce(r),fee,flush=True)
    contrasts={}
    for stage in ("fixed","both"):
        for k in list(SETS)[1:]:
            target="signal" if k=="combined" else "copy"
            contrasts[k+"_"+target+"_"+stage]=diff(actual[k+"_"+stage],actual[target+"_"+stage])
    for k in SETS:
        contrasts[k+"_conditional"]=diff(actual[k+"_both"],actual[k+"_fixed"])
    with path.open("x")as f:
        json.dump(dict(phase=phase,sources={k:digest(store/k)for k in names},plans=plans,scores=scores,
                       contrasts=contrasts,seconds=time.monotonic()-tm),f,sort_keys=True,indent=2,allow_nan=False)
        print(file=f)


if __name__=="__main__":
    run(Path(sys.argv[1]),sys.argv[2])
