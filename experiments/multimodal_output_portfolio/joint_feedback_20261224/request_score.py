"""Reference the sealed response against ORIGIN PyTorch, evaluating the withheld targets here only."""
from pathlib import Path
import json
from time import perf_counter
from math import prod,log as ln
import numpy as np
import torch
from request_compile import model,sample,prepare,apply,read,check_sources,digest
from request_book import check,FEES,UNIT,CAP
from origin_surface import Market,U,V
from tree_policy import dump

SOURCES=("REQUEST.md","request_book.py","request_compile.py","request_host.py","request_run.py",
         "request_score.py","test_request_host.py","origin-plans.json","origin-training.json",
         "origin_encoder.py","origin_plans.py","origin_surface.py","sense.py","sense.hia","sense-build.json",
         "tree_reserve.py","grid_stream.py","late_eval.py")


def text_mass(row,allowed,rectangle,raw):
    # Compute probability of the observable phrase event under the entire reported mixture.
    total=0.
    worst=0.
    n=0
    check(row["mask"]==sum(int(bit)<<k for k,bit in enumerate(allowed)),"mask")
    check(len(row["terms"])==len(raw),"mixture length")
    for j,(scale,*blocks) in enumerate(row["terms"]):
        check(len(blocks)==4 and scale>=0.,"product measure")
        mass=1.
        for v,(a,b) in zip(blocks,((0,4),(4,8),(8,33),(33,43))):
            z=raw[j,a:b].clone().double()
            if a==0:
                z[allowed==0]=-torch.inf
            worst=max(worst,float(abs(z.softmax(0).numpy()-v).max()))
            check(len(v)==b-a and min(v)>=0. and abs(sum(v)-1.)<=2.e-15,"category law")
            mass*=np.dot(v,rectangle[a:b])
            n+=len(v)
        total+=scale*mass
    check(row["prior"]>=1./64 and abs(row["prior"]+sum(t[0] for t in row["terms"])-1.)<2.e-15,
          "normalization")
    prior=np.dot(rectangle[:4],allowed)/sum(allowed)
    prior*=prod(rectangle[a:b].mean() for a,b in ((4,8),(8,33),(33,43)))
    return float(total+row["prior"]*prior),worst,n


def verify(folder,name,p,net,s):
    location=folder/name
    log=read(location/"receipt.json")
    payload=location/"private.json"
    check(log["prediction_hash"]==digest(payload) and log["lib"]==read("sense-build.json")["shared"],"sealed")
    rows=read(payload)
    rule=read("origin-plans.json")
    check_sources(rule)
    plans,_=apply(rule,s,"plans")
    expected=[]
    for blind in (True,False):
        net.blind=blind
        order,z,physical=net.deliver(p,True,"on")
        y,err,fee,qty=net.price(p,True,"on")
        levels=net.path(p,qty,physical)
        expected.append((z[1],levels[1].numpy(),qty[1].numpy(),fee[1].numpy(),err[1].numpy(),y[1].numpy()))
    x=net.initial(p)[1].numpy()
    check(len(rows)==84 and (name=="forced")==log["force"],"release")
    differences=dict(order=0.,levels=0.,text=0.,physical_error=0.,cost=0.,quality=0.,categories=0.)
    pay=np.zeros(len(rows),bool)
    send=np.zeros_like(pay)
    values=np.empty((len(rows),4))
    costs=np.empty_like(values)
    errors=np.empty((len(rows),4,4))
    count=0
    def note(key,a,b):
        differences[key]=max(differences[key],float(np.max(abs(np.asarray(a)-b))))
    for i,r in enumerate(rows):
        fee=FEES[i%6]
        orders,forward=plans[i%6]["optional"]
        pay[i]=(name!="forced" and orders[5,s.g[2][i]])
        send[i]=pay[i] and forward[5,s.r[2][i]]
        check((r["index"],r["fee"],r["buy"],r["sent"],r["retained"])==
              (i,fee,pay[i],send[i],256-pay[i]*fee),"admission")
        check(np.array_equal(x[i],r["initial"]) and len(r["rows"])==4,"origin")
        z,q,bill,cost,target,value=expected[int(send[i])]
        ix=p.tree.raw[-1][i]
        delta=0
        for t,row in enumerate(r["rows"]):
            delta+=sum(row["units"])
            check(UNIT-delta==row["remaining"],"escrow")
            note("order",row["units"],bill[i,t]*CAP)
            note("levels",row["levels"],q[i,t])
            text,worst,n=text_mass(row,p.command[ix,t].numpy().astype(float),p.labels[i].numpy().astype(float),
                                   z[ix,:t+1])
            count+=n
            note("categories",worst,0.)
            note("order",[v[0] for v in row["terms"]],bill[i,:t+1,0]*(63./64.))
            err=np.r_[-ln(text),(row["levels"]-p.y[i].double().numpy())**2]/p.scale.numpy()
            note("text",err[0],target[i,t,0])
            note("physical_error",err[1:],target[i,t,1:])
            errors[i,t]=err
            basefee=(delta/UNIT+[0.,.25,.5,1.][t])/256.
            note("cost",basefee,cost[i,t])
            costs[i,t]=basefee+(fee/256. if pay[i] and t>=2 else 0.)
            v=1.-err.sum()/8.-max(err)*.5
            note("quality",v-basefee,value[i,t])
            values[i,t]=v-costs[i,t]
    print(name,differences,flush=True)
    check(differences["cost"]==differences["order"]==0. and differences["levels"]<1.e-12 and
          differences["physical_error"]<2.e-11 and differences["categories"]<2.e-14 and
          max(differences.values())<1.e-6,"separate evaluation")
    # The publicly known calendar fee is part of the information at time zero.
    # Each 14-case panel has its own tree, then the six roots form an equiprobable lottery.
    by_price=[]
    for j in range(6):
        idx=np.arange(j,84,6)
        features=p.features[p.tree.groups[-1][idx]].numpy()
        m=Market(features,np.full(14,1./14))
        by_price.append(m.scalar(values[idx],pay[idx]))
    info=dict(maxima=differences,terms=count,ticks=84*4*4,levels=84*4*3,periods=84*4,
              costs=float(costs.mean()),errors=errors.mean((0,1)).tolist(),means=float(values.mean()),
              roots=by_price,ce=float(V(np.mean(U(np.asarray(by_price),.45)),.45)))
    return dict(simulation=log,reference=info),values,errors,pay,send


@torch.no_grad()
def run(folder):
    info=read(folder/"manifest.json")
    check(all(digest(folder/k)==v for k,v in info.pop("inputs").items()),"stream bytes")
    units=prepare()
    p,net,s=model(units,sample())
    t=perf_counter()
    live,u,a,pay,send=verify(folder,"live",p,net,s)
    forced,v,b,_,_=verify(folder,"forced",p,net,s)
    check(np.array_equal(a[~send],b[~send]) and np.array_equal(a[:,:2],b[:,:2]) and
          np.array_equal(u[~pay],v[~pay]),"no unearned information")
    diff=u-v
    changed=(a!=b).any((1,2))
    check(np.all(~changed|send),"causal delivery")
    for i in np.flatnonzero(pay&~send):
        check(np.max(abs(diff[i,2:]+FEES[i%6]/256.))<2.e-13,"suppressed yet paid")
    gap=live["reference"]["ce"]-forced["reference"]["ce"]
    result=dict(used_dev=True,chosen_before_service=True,compile=info,live=live,forced=forced,
                effect=dict(ce=gap,mean=float(diff.mean()),changed=int(changed.sum()),
                   improved=int((diff.mean(1)>1.e-12).sum()),lost=int((diff.mean(1)<-1.e-12).sum()),
                   suppressed=int((pay&~send).sum()),paid_but_muted=sum(FEES[i%6] for i in np.flatnonzero(pay&~send))),
                seconds=perf_counter()-t,sources={k:digest(k) for k in SOURCES})
    print(result["effect"])
    dest=Path("request-evaluation.json")
    check(not dest.exists(),"fresh proof")
    dump(dest,result)


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
