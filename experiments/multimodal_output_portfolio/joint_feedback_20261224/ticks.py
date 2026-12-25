"""Separable price bounds for joint integer allocation across three physical modalities."""
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.special import softmax

from blend import Q,SPAN,SETS,FEES,ce,check,digest,diff,errors,gross,read
from tick_math import settlement,search

MARKET={"whole":[1,2,3,4],"holes":[5,6,7,8],"signal":[0,9,10],"combined":[0,9,10,5,6,7,8]}


class Pool:
    def __init__(self,data,ix,seed,stage,j):
        self.y=data["text"][ix,2]
        self.D=[]
        self.P=[]
        self.div=[]
        self.base={key:[]for key in SETS}
        for h,s in enumerate(SPAN):
            a=np.stack([data[f"d{h+1}_{i}"]for i in ix]).astype(np.int64)
            p=np.stack([data[f"p{h+1}_{i}"]for i in ix]).astype(np.int64)
            self.D.append(a)
            self.P.append(p)
            self.div.append(s*s*a.shape[-1])
            for k,scope in SETS.items():
                plan=seed[k+"_"+stage+"_"+str(j)]
                check(plan["t"]==2,"prior text")
                u=np.array(plan["choices"][2]["units"][h],np.int64)
                self.base[k].append(np.stack([errors(u,e[scope],q)[0]for e,q in zip(a,p,strict=True)]))

    def price(self,h,a):
        return np.sum(a*a,1)/self.div[h]

    def execute(self,name,h,leg):
        anchor="signal" if name in ("signal","combined") else "copy"
        a=self.base[anchor][h]
        k,u=leg
        if k<0:
            check(k==-1 and u==0,"retained")
            return self.base[name][h]
        check(k in MARKET[name] and 0<=u<=Q,"order")
        b=self.D[h][:,k]
        return settlement(a,b,self.P[h],u,Q)

    def evaluate(self,name,order):
        m=np.stack([self.price(h,self.execute(name,h,leg))for h,leg in enumerate(order)],1)
        q=np.column_stack((self.y,1.-m))
        net=gross(q)-FEES[2]
        return net,q

    def decide(self,name):
        anchor="signal" if name in ("signal","combined") else "copy"
        order=[[-1,0]]*3
        path=[]
        best=ce(self.evaluate(name,order)[0])
        upper=np.inf
        for _ in range(4):
            r,q=self.evaluate(name,order)
            low=q.argmin(1)
            slopes=softmax(-r)[:,None]*(.125+.5*(low[:,None]==np.arange(1,4)))
            book=[]
            lines=[]
            gap=0.
            for h in range(3):
                a=self.base[anchor][h]
                w=slopes[:,h]/self.div[h]
                k0=[-1,0]
                v0=float(slopes[:,h]@self.price(h,self.base[name][h]))
                offers=[dict(order=k0,price=v0)]
                for k in MARKET[name]:
                    b=self.D[h][:,k]
                    x,y,record=search(a,b,self.P[h],w,Q)
                    offers.append(dict(order=[k,x],price=y,**record))
                chosen=min(offers,key=lambda z:z["price"])
                old=float(slopes[:,h]@(1.-q[:,h+1]))
                gap+=old-chosen["price"]
                book.append(chosen["order"])
                lines.append(dict(old=old,offers=offers))
            v=ce(self.evaluate(name,book)[0])
            check(gap>=-2.e-12 and v<=best+gap+2.e-12,"support")
            upper=min(upper,best+max(0.,gap)+2.e-12)
            path.append(dict(reference=best,support=gap,lines=lines,candidate=v))
            if v>best:
                best=v
                order=book
            else:
                break
            if upper-best<=1.e-11:
                break
        check(best<=upper+2.e-12 and ce(self.evaluate(name,order)[0])==best,"reprice")
        return dict(order=order,iterations=path,actual=best,bound=upper,n=len(self.y))


def run(store,phase):
    t=time.monotonic()
    train=phase=="training"
    out=store/("ticks-"+phase+".json")
    check(phase in ("training","evaluation") and not out.exists(),"new")
    names=["TICKS.md","tick_math.py","ticks.py","blend.py","blend-training.json",
           "blend-bank-"+phase+".json","blend-"+phase+".json","offer-training.json"]
    seed=read(store/names[4])
    bank=read(store/names[5])
    bench=read(store/names[6])
    data=store/("blend-bank-"+phase+".npz")
    check(bank["cache"]==digest(data) and all(digest(store/k)==v for x in (seed,bank,bench)
          for k,v in x["sources"].items()),"prices")
    with np.load(data,allow_pickle=False) as z:
        data={k:z[k]for k in z.files}
    hi=data["rate"]>read(store/names[7])["thresholds"]["rate"]
    decisions={}
    if not train:
        names.append("ticks-training.json")
        ref=read(store/names[-1])
        check(all(digest(store/k)==v for k,v in ref["sources"].items()),"freeze")
        decisions=ref["decisions"]
    scores={}
    delta={}
    allrows={}
    for stage in ("fixed","both"):
        groups=[np.arange(8)]if stage=="fixed" else [np.flatnonzero(~hi),np.flatnonzero(hi)]
        rows={k:np.zeros(8)for k in list(MARKET)+["copy"]}
        raw={k:x.copy()for k,x in rows.items()}
        quality={k:np.zeros((8,4))for k in rows}
        for j,ix in enumerate(groups):
            pool=Pool(data,ix,seed["plans"],stage,j)
            for name in rows:
                key=f"{name}_{stage}_{j}"
                raw[name][ix]=pool.evaluate(name,[[-1,0]]*3)[0]
                if name=="copy":
                    plan=[[-1,0]]*3
                else:
                    if train:
                        decisions[key]=pool.decide(name)
                    plan=decisions[key]["order"]
                rows[name][ix],quality[name][ix]=pool.evaluate(name,plan)
                if train and name!="copy":
                    f=decisions[key]
                    print(key,len(f["iterations"]),f["bound"]-f["actual"],round(time.monotonic()-t,2),flush=True)
        for k,z in rows.items():
            key=k+"_"+stage
            check(abs(ce(raw[k])-bench["scores"][key]["actual"])<1.e-12,"old")
            scores[key]=dict(ce=ce(z),quality=quality[k].mean(0).tolist(),mean=float(z.mean()))
            allrows[key]=z
            delta[key+"_update"]=diff(z,raw[k])
            target="signal" if k=="combined" else "copy"
            delta[key+"_relative"]=diff(z,rows[target])
            if stage=="both":
                delta[k+"_condition"]=diff(z,allrows[k+"_fixed"])
    with out.open("x") as f:
        json.dump(dict(phase=phase,decisions=decisions,scores=scores,comparisons=delta,
                       seconds=time.monotonic()-t,sources={k:digest(store/k) for k in names}),
                  f,indent=2,sort_keys=True,allow_nan=False)
        print(file=f)
    print(phase,delta["combined_both_relative"],flush=True)


if __name__=="__main__":
    run(Path(sys.argv[1]),sys.argv[2])
