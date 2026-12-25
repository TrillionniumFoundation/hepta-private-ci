"""Train, two used GRID development panels, two supplements, and first disclosed Lombard lists."""
from pathlib import Path
from types import SimpleNamespace
import os
import time
import numpy as np

from innovation_plans import prepare,outcomes,read,digest,dump,check_sources,require,PRICES
from innovation_fee import Fee
from origin_eval import combine,mean_dict,person,weights,panels,NAMES
from late_eval import Price,optional,root,apply,scores

IDS=np.arange(24).reshape(3,2,2,2)
STATIC=IDS[:,:,0,:].ravel()
MOVING=IDS[:,:,1,:].ravel()


def terms(units,raw):
    data=outcomes(units,raw)
    plan=read("stream-plans.json")
    check_sources(plan)
    choices=[apply(plan,data[0],k)for k in ("plans","matched","erased")]
    require(all(t[1]==choices[0][1]for t in choices),"coverage")
    return data,[t[0] for t in choices],choices[0][1]


def value(info,index,w,full=True):
    (s,a,b,c,errors,cost,pilot,simple),rules,_=info
    def reindex(groups):
        q=[np.unique(g[index],return_inverse=True)for g in groups]
        return [r[1] for r in q],q[2][0]
    coarse,g=reindex(s.g)
    fine,r=reindex(s.r)
    cells=SimpleNamespace(bit=s.bit[index],g=coarse,r=fine)
    plans=[[{k:(v[:,g],x[:,r]) for k,(v,x) in row.items()}for row in group]for group in rules]
    active,off,erase=[Price(cells,y[:,:,index],w,"recursive")for y in (a,b,c)]
    t=scores(active,plans[0])
    out={k:root(v) for k,v in t.items()}
    for k,p,rule in (("same",off,0),("matched",off,1),("cut",erase,0),("refit",erase,2)):
        out[k]=root(optional(p,plans[rule]))
    prior=Price(cells,np.stack([pilot[:,index]]*2),w,"recursive")
    out["pilot"]=prior.root_value("gate",prior.close)
    if not full:
        return out
    fee=Fee(active,plans[0])
    base,grad=fee.compare(plans[0],cells,w)
    permutation=IDS[:,:,[1,0],:].ravel()
    shifted=out["optional"][permutation]
    verify=0.
    detail={}
    for k,y in (("control",shifted),("first",out["pilot"][1]),("pilot",out["pilot"][2]),("erase",out["cut"])):
        comp,gap=fee.solve(y)
        detail[k]=comp
        verify=max(verify,gap)
    field=[]
    for f,row in zip(PRICES,plans[0]):
        pay,send=row["optional"]
        buy=pay[:,coarse[2]]
        use=buy&send[:,fine[2]]
        e=np.where(use[:,:,None],errors[1][:,index],errors[0][:,index])
        field.append(np.column_stack((buy@w,use@w,(buy@w)*f/512.,cost[:,index]@w,
                                      np.einsum("mij,i->mj",e,w))))
    return out,dict(**detail,gradient=fee.gradient),np.mean(field,0),np.einsum(
        "mij,i->mj",simple[:,index],w),np.array([base,grad,verify]),t["optional"]


def differences(table):
    g=table["optional"][...,MOVING]
    result={k:(g-table[k][...,MOVING]).mean(-1)for k in
            ("same","matched","cut","refit","decline","send","static","buy")}
    result["control"]=(g-table["optional"][...,STATIC]).mean(-1)
    for i,k in enumerate(("persistence","initial_ridge","stream_ridge")):
        result[k]=g.mean(-1)-table["pilot"][...,i]
    grid=g.reshape(*g.shape[:-1],3,2,2)
    a,b,c,d=[grid[...,j,k].mean(-1) for j,k in ((0,0),(0,1),(1,0),(1,1))]
    return dict(**result,B_A=b-a,D_C=d-c,D_B=d-b,interaction=d-c-b+a)


def collect(key,n,missing,items,per):
    # For Lombard, mean of compensators is computed only after each separate inversion.
    merged=[mean_dict(combine(list(col))) if isinstance(col[0],dict) else
            np.stack(col).max(0) if i==4 else np.mean(col,axis=0)
            for i,col in enumerate(zip(*items,strict=True))]
    prices,fee,activity,loss,err,by_price=merged
    change=differences(prices)
    paired=differences(combine(per))
    require(np.max(abs(prices["optional"][STATIC]-prices["cut"][STATIC]))<2.e-12,"frozen")
    require(err[0]<1.e-10 and err[1]<2.e-7 and err[2]<2.e-10,"pricing")
    return dict(data=key,n=n,missing=missing,groups=len(per),markets=len(items),
        prices={k:v.tolist()for k,v in prices.items()},activity=activity.tolist(),pilot_loss=loss.tolist(),
        raw=by_price.tolist(),compensation={k:v.tolist()for k,v in fee.items()},
        checks=err.tolist(),changes=change,signs={k:person(x)for k,x in paired.items()})


def grid(key,units,raw,ids):
    w,each=weights(ids)
    info=terms(units,raw)
    central=value(info,np.arange(len(raw)),w)
    per=[]
    for h in each:
        loc=np.flatnonzero(h)
        per.append(value(info,loc,h[loc],False))
    return collect(key,len(raw),info[-1],[central],per)


def transfer(units):
    from origin_population import first_panel
    raw,parts=first_panel()
    info=terms(units,raw)
    def avg(rows):
        return [mean_dict(combine(list(col))) if isinstance(col[0],dict) else
                np.stack(col).max(0) if i==4 else np.mean(col,axis=0)
                for i,col in enumerate(zip(*rows,strict=True))]
    groups=[]
    for group in parts:
        cases=[]
        for speaker in group:
            for idx in speaker:
                cases.append(value(info,idx,np.full(len(idx),1./len(idx))))
        groups.append(avg(cases))
    result=collect("first_lists",len(raw),info[-1],groups,[g[0] for g in groups])
    result["markets"]=sum(4*len(g) for g in parts)
    return result


def run():
    units=prepare()
    t=time.monotonic()
    files=("innovation_eval.py","innovation_plans.py","stream-plans.json","innovation_fee.py",
           "late_eval.py","demand_eval.py","origin_eval.py","origin_population.py","grid_stream.py",
           "lombard-blind.json","lombard-trial.json")
    refs={k:digest(k)for k in files}
    source=panels(Path(os.environ["GRID_ROOT"]))
    for key in (*NAMES,"first_lists"):
        path=Path("stream-"+key+".json")
        if path.exists():
            prior=read(path)
            require(prior["sources"]==refs and prior["data"]==key,"resume")
            continue
        rec=transfer(units) if key=="first_lists" else grid(key,units,*source[key])
        require(all(digest(k)==v for k,v in refs.items()),"stable")
        dump(path,dict(sources=refs,exploratory=True,**rec))
        print(key,round(time.monotonic()-t,2),[round(rec["changes"][k],7) for k in
              ("control","cut","same","initial_ridge","stream_ridge","interaction")],flush=True)


if __name__=="__main__":
    run()
