"""Delete one scheduled write at a time. No changes are made to learned weights."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from candidate_image import Candidate,Streams
from event_data import Q,sample,inputs
from event_fit import ident
from event_kernel import H,Pair
from event_test import LOCK
from fused_step import ALWAYS,unpack
from replay import HERE,digest,read,same
from write_adjoint import Forward,Metric,forecast,reverse,sign,value

MODES=("every","periodic","event")
DYNAMIC="reactive"


def tick(api,x,m,z,w,tau,radius,registers,counts):
    write,nz,nw=unpack(api.joint(x+H,m+H,z+H,w+H,tau,radius))
    counts["event_step"]+=1
    expected=(radius==ALWAYS or abs(x-m)>radius)
    same(write,expected,"actual intervention action")
    nm=registers.advance(write,x)
    counts["f0"]+=2+2*int(write)
    same(nm,x if write else m,"current read")
    def step(prior,drive):
        n=tau*prior+drive
        return sign(n)*(abs(n)//(tau+1))
    same((nz,nw),(step(z,nm),step(w,z)),"two numerical traces")
    return nm,nz,nw,int(write)


def baseline(api,x,option,counts):
    mode,r,tau=option
    pair=Pair(api)
    first=pair.advance(True,x[0])
    counts["f0"]+=5
    rows=[(first,first,0,1)]
    images=[tuple(pair.state)]
    for i,v in enumerate(x[1:],1):
        radius=r if mode=="event" else ALWAYS if mode=="every" or i%r==0 else 2*H
        rows.append(tick(api,v,*rows[-1][:3],tau,radius,pair,counts))
        images.append(tuple(pair.state))
    return rows,images,pair.history.hexdigest()


def path(api,x,t,src,metric,option,end,dynamic,counts):
    base,images,residual,poly=src
    m,z,w=base[t-1][:3]
    pair=Pair(api)
    pair.state=list(images[t-1])
    pair.first,pair.latest=x[0],m
    delta=m-base[t][0]
    mode,r,tau=option
    if dynamic and mode!="event":
        raise ValueError("only the event strategy depends on past actions")
    forward=Forward()
    charge=linear=curvature=changed=traces=0
    for i in range(t,end):
        v=x[i]
        bm,bz,bw,buy=base[i]
        radius=2*H if i==t else r if dynamic else ALWAYS if buy else 2*H
        m,z,w,action=tick(api,v,m,z,w,tau,radius,pair,counts)
        if i==t:
            same((buy,action),(1,0),"removed exactly the requested write")
        elif not dynamic:
            same(buy,action,"fixed calendar")
        else:
            changed+=int(buy!=action)
        traces+=int((m,z,w)!=(bm,bz,bw))
        charge+=2*(action-buy)
        new=metric.residual(i,forecast(v,m,z,metric.weights))
        diff=tuple(a-b for a,b in zip(new,residual[i],strict=True))
        if not dynamic:
            forward.push(metric,residual[i],m-bm,z-bz,diff)
        for j,(e,g) in enumerate(zip(residual[i],diff,strict=True)):
            linear+=2*e*g
            curvature+=g**2
            if i==t and j==0:
                earliest=metric.factor*(linear+curvature)+charge*metric.unit
        if i==t:
            local=metric.factor*(linear+curvature)+charge*metric.unit
    raw=metric.factor*(linear+curvature)
    exact=raw+metric.unit*charge
    item=dict(point=t,earliest=earliest,local=local,linear=metric.factor*linear+charge*metric.unit,
              raw=raw,credit=exact,calls=charge,changed=changed,traces=traces,
              receipt=pair.history.hexdigest())
    if not dynamic:
        same(charge,-2,"cost of one additional macro write")
        lin,quad,estimate,error=value(metric,poly[t],delta,end-t)
        same(forward.finish(metric,lin,quad,charge,exact),estimate,"forward/backward")
        if abs(estimate-exact)>error:
            raise ValueError("pre-intervention error")
        decisive=abs(estimate)>error
        if decisive:
            same(sign(estimate),sign(exact),"sign outside band")
        item.update(decisive=decisive,approx=sign(estimate),
                    proxy_error=float(abs(estimate-exact)/metric.den),band=float(F(error,metric.den)))
    return item


def summary(rows,den):
    def total(test):
        return sum(int(test(r)) for r in rows)
    def agrees(k):
        return total(lambda r:r[k]*r["credit"]>0)
    def sign_flip(k):
        return total(lambda r:r[k]*r["credit"]<0)
    info=dict(n=len(rows),useful=total(lambda r:r["credit"]>0),zero=total(lambda r:r["credit"]==0),
              first_agree=agrees("earliest"),local_agree=agrees("local"),
              first_flip=sign_flip("earliest"),local_flip=sign_flip("local"),
              curvature_flip=sign_flip("linear"),price_flip=sign_flip("raw"),
              changed=total(lambda r:r["changed"]>0),different_future_actions=sum(r["changed"] for r in rows),
              cost_differs=total(lambda r:r["calls"]!=-2),higher_cost=total(lambda r:r["calls"]>0),
              same_cost=total(lambda r:r["calls"]==0),lower_cost=total(lambda r:r["calls"]<0),
              call_delta=sum(r["calls"] for r in rows),affected=sum(r["traces"] for r in rows),
              units=den,credit_sum=sum(r["credit"] for r in rows),
              digest=ident(rows))
    info["mean"]=float(F(info["credit_sum"],den*len(rows))) if rows else None
    if rows and "decisive" in rows[0]:
        info.update(decisive=total(lambda r:r["decisive"]),approx_flip=sign_flip("approx"),
                    largest_error=max(r["proxy_error"] for r in rows),largest_bound=max(r["band"] for r in rows))
    return info


def source(api,root,name,counts):
    x,truth,info=sample(root,name,"test")
    start,end=info["b"],info["n"]-4
    past=read("event_lock.json")["sources"][name]
    used=read("event_score.json")["sources"][name]["scores"]
    table={}
    for mode in MODES:
        plan=past["choices"][mode]
        option,weights=plan["option"],plan["weights"]
        metric=Metric(x,truth,info["a"],weights,option[-1])
        same(metric.scale,F(past["normalizer"]),"unclipped targets")
        rows,images,history=baseline(api,x,option,counts)
        same(history,used[mode]["register"],"base stream")
        predicts=[forecast(v,m,z,weights) for v,(m,z,_,_) in zip(x,rows,strict=True)]
        same(ident(predicts[start:end]),used[mode]["prediction"],"base forecasts")
        residual=[metric.residual(i,predicts[i]) for i in range(end)]
        calendar=[r[3] for r in rows]
        poly=reverse(metric,residual,calendar,start,end)
        same(len(poly),used[mode]["writes"],"retained intervention set")
        src=rows,images,residual,poly
        fixed=[path(api,x,t,src,metric,option,end,False,counts) for t in sorted(poly)]
        table[mode]=summary(fixed,metric.den)
        if mode=="event":
            actual=[path(api,x,t,src,metric,option,end,True,counts) for t in sorted(poly)]
            for a,b in zip(fixed,actual,strict=True):
                same([a[k] for k in ("point","earliest","local")],[b[k] for k in ("point","earliest","local")],"same intervention")
                if b["changed"]==0:
                    same((a["credit"],a["receipt"]),(b["credit"],b["receipt"]),"unchanged calendar")
            q=summary(actual,metric.den)
            q["calendar_flip"]=sum(a["credit"]*b["credit"]<0 for a,b in zip(fixed,actual,strict=True))
            q["calendar_different"]=sum(a["credit"]!=b["credit"] for a,b in zip(fixed,actual,strict=True))
            q["meets"]=q["n"]>0 and 5*q["first_agree"]>=4*q["n"]
            table[DYNAMIC]=q
    return table


def evaluate(api,root):
    same(digest(HERE/"event_lock.json"),LOCK,"prior weights")
    same(digest(HERE/"event_score.json"),"09744f2005c2465cc5bbd769729944583c76356ded6e6a24d57f08709a6eefac","old results")
    counts=Counter()
    table={name:source(api,root,name,counts) for name in inputs()}
    total={}
    for k in (*MODES,DYNAMIC):
        rows=[v[k] for v in table.values()]
        total[k]={p:sum(x[p] for x in rows) for p in rows[0] if p not in ("units","credit_sum")
                  and isinstance(rows[0][p],int)}
        if k!=DYNAMIC:
            for p in ("largest_error","largest_bound"):
                total[k][p]=max(row.get(p,0) for row in rows)
        n=total[k]["n"]
        total[k]["mean_per_write"]=float(sum(F(row["credit_sum"],row["units"]) for row in rows)/n)
    same([total[k]["n"] for k in (*MODES,DYNAMIC)],[1307,443,682,682],"all writes")
    same(counts["f0"],api.count[2],"f0 count")
    t=total[DYNAMIC]
    return dict(sources=table,total=total,calls=dict(counts),
                first_passed=t["meets"]>=8 and 5*t["first_agree"]>=4*t["n"],
                files={p:digest(HERE/p) for p in ("candidate_lock.json","CREDIT_PLAN.md","event_lock.json",
                        "event_score.json","write_interventions.py","write_adjoint.py")})


if __name__=="__main__":
    api=Streams(Candidate(Path(sys.argv[1]).resolve()))
    print(json.dumps(evaluate(api,Path(sys.argv[2]).resolve()),indent=2,sort_keys=True))
