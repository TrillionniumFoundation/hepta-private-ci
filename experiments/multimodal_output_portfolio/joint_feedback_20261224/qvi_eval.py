"""Five reused panels, a common recursive evaluator and independent refits only on TRAIN."""
from pathlib import Path
import time
import os
import numpy as np
from qvi_plans import prepare,outcomes,read,check_sources,digest,dump,require
from origin_plans import prepare as earlier,outcomes as other
from origin_eval import value,combine,mean_dict,panels,NAMES,weights,person,apply

IDS=np.arange(24).reshape(3,2,2,2)


def data(units,old,raw):
    z=read("qvi-plans.json")
    ref=read("origin-plans.json")
    check_sources(z)
    check_sources(ref)
    s,a,b,c,e,cost,changed,diag=outcomes(units,raw)
    g,y,*_,passive=other(old,raw)
    require(s.codes==g.codes and np.array_equal(s.bit,g.bit)and
            all(np.array_equal(x,v)for x,v in zip(s.g+s.r,g.g+g.r,strict=True)),"prefix codes")
    plans=[apply(z,s,k)for k in ("plans","matched","erased")]+[apply(ref,s,"plans")]
    require(all(x[1]==plans[0][1]for x in plans),"coverage")
    return (s,(a,b,c,y),[x[0]for x in plans],passive,e,cost,plans[0][1]),diag,changed


def differences(table):
    y=table["optional"]
    res={}
    for j,name in enumerate(("default","input")):
        ids=IDS[:,:,j,:].ravel()
        z=y[...,ids].reshape(*y.shape[:-1],3,2,2)
        a,b,c,d=[z[...,h,r].mean(-1)for h,r in ((0,0),(0,1),(1,0),(1,1))]
        for metric,v in (("B_A",b-a),("D_C",d-c),("D_B",d-b),("interaction",d-c-b+a)):
            res[name+"_"+metric]=v
    for i,name in enumerate(("scalar","law")):
        idx=IDS[:,i,1,:].ravel()
        y0=y[...,idx]
        res[name+"_primary"]=(y0-y[...,idx-2]).mean(-1)
        for key in ("same","matched","cut","relearn","decline","static","buy","send"):
            res[name+"_"+key]=(y0-table[key][...,idx]).mean(-1)
        res[name+"_origin"]=(y0-table["old"][...,idx-2]).mean(-1)
        for j,key in enumerate(("mean","first","linear")):
            res[name+"_"+key]=y0.mean(-1)-table["passive"][...,j]
    res["initialization_interaction"]=res["law_primary"]-res["scalar_primary"]
    return res


def collect(k,n,info,diag,changed,table,activity,by,extra):
    v,signs=differences(table),differences(by)
    past=read("origin-"+k+".json")
    gap=float(abs(table["old"]-past["prices"]["optional"]).max())
    ctrl=IDS[:,:,0,:].ravel()
    require(gap<2.e-11 and past["n"]==n and past["missing"]==info[-1] and
            abs(table["optional"][ctrl]-table["cut"][ctrl]).max()<2.e-11,"anchors")
    return dict(dataset=k,n=n,groups=len(by["optional"]),gap=gap,missing=info[-1],changes=v,
        prices={name:x.tolist()for name,x in table.items()},activity=activity.tolist(),
        individual={name:person(d)for name,d in signs.items()},physical=diag,changed=changed.tolist(),**extra)


def grid(units,old,k,raw,ids):
    info,diag,change=data(units,old,raw)
    w,each=weights(ids)
    table,activity,fee=value(info,np.arange(len(raw)),w,True)
    by=combine([value(info,np.flatnonzero(h),h[h>0]) for h in each])
    return collect(k,len(raw),info,diag,change,table,activity,by,dict(fees={k:a.tolist()for k,a in fee.items()}))


def transfer(units,old):
    from origin_population import first_panel
    raw,parts=first_panel()
    info,diag,change=data(units,old,raw)
    sets=[]
    spent=[]
    for group in parts:
        cases=[value(info,idx,np.full(len(idx),1./len(idx)),True)for speaker in group for idx in speaker]
        sets.append(mean_dict(combine([v[0]for v in cases])))
        spent.append(np.mean([v[1]for v in cases],axis=0))
    by=combine(sets)
    return collect("first_lists",len(raw),info,diag,change,mean_dict(by),np.mean(spent,0),by,{})


def run():
    inputs=("qvi_eval.py","qvi_plans.py","qvi-plans.json","origin_eval.py","origin_plans.py","origin-plans.json",
          "late_eval.py","demand_eval.py","origin_population.py","lombard-trial.json","lombard-blind.json")
    refs={k:digest(k)for k in inputs}
    t=time.monotonic()
    units=prepare()
    old=earlier()
    sets=panels(Path(os.environ["GRID_ROOT"]))
    for k in (*NAMES,"first_lists"):
        dest=Path("qvi-"+k+".json")
        src="origin-"+k+".json"
        sources={**refs,src:digest(src)}
        if dest.exists():
            require(read(dest)["sources"]==sources,"resume")
            continue
        record=transfer(units,old)if k=="first_lists"else grid(units,old,k,*sets[k])
        require(all(digest(q)==h for q,h in sources.items()),"unchanged")
        dump(dest,dict(sources=sources,exploratory=True,**record))
        print(k,round(time.monotonic()-t,2),[round(float(record["changes"][tag]),7) for tag in
            ("law_primary","law_cut","law_same","law_origin","input_D_C","input_D_B")],flush=True)


if __name__=="__main__":
    run()
