"""Five reused panels, a common recursive evaluator and independent refits only on TRAIN."""
from pathlib import Path
import time
import os
import numpy as np
from qvi_bias_plans import prepare,outcomes,read,check_sources,digest,dump,require
import torch
from qvi_plans import prepare as earlier
from qvi_bias_plans import one,panel,Signals,paths
from origin_eval import value,combine,mean_dict,panels,NAMES,weights,person,apply

IDS=np.arange(24).reshape(3,2,2,2)


@torch.no_grad()
def other(units,raw):
    code,train,state,meta=units
    p=panel(code,train,raw)
    s=Signals(p)
    y=np.empty((2,24,len(raw),4))
    for i in range(24):
        net=one(p,code["Population"],i,state,meta)
        y[:,i:i+1]=paths(net,p,s,"on",False)[0]
    controls=[]
    for start in (p.start.expand_as(p.encoder),p.encoder,
                  (p.start+p.ols*(p.encoder-p.origin_mean)).clamp(0.,1.)):
        error=torch.cat((-p.base.double().log()[...,None],
                  (start-p.y).double().square()[:,None].expand(-1,4,-1)),2)/p.scale
        controls.append((1.-error.sum(2)/8.-error.amax(2)/2.-net.fee.double()/256.).numpy())
    return s,y,np.stack(controls)


def data(units,old,raw):
    z=read("bias-plans.json")
    ref=read("qvi-plans.json")
    check_sources(z)
    check_sources(ref)
    s,a,b,c,e,cost,changed,diag=outcomes(units,raw,os.environ.get("BIAS_CACHE"))
    g,y,*_,passive=other(old,raw)
    require(s.codes==g.codes and np.array_equal(s.bit,g.bit)and
            all(np.array_equal(x,v)for x,v in zip(s.g+s.r,g.g+g.r,strict=True)),"prefix codes")
    plans=[apply(z,s,k)for k in ("plans","matched","erased")]+[apply(ref,s,"plans")]
    require(all(x[1]==plans[0][1]for x in plans),"coverage")
    return (s,(a,b,c,y),[x[0]for x in plans],passive,e,cost,plans[0][1]),diag,changed


def differences(table):
    new=table["optional"]
    old=table["old"]
    res={}
    for b,tag in enumerate(("scalar","law")):
        i=IDS[:,b,0].ravel()
        j=i+2
        x00,x01,x10,x11=old[...,i],new[...,i],new[...,j],old[...,j]
        def post(name,x):
            res[tag+"_"+name]=x.mean(-1)
        post("single",x10-x00)
        post("double",x11-x01)
        post("bias_constant",x01-x00)
        post("bias_input",x11-x10)
        post("interaction",x11-x10-x01+x00)
        post("diagonal",x11-x00)
        for key in ("same","matched","cut","relearn","decline","static","buy","send"):
            post(key,x10-table[key][...,j])
        for index,label in enumerate(("mean","first","linear")):
            res[tag+"_"+label]=x10.mean(-1)-table["passive"][...,index]
    a,b,c,d=[new[...,IDS[:,h,1,r]].mean(-1)for h,r in ((0,0),(0,1),(1,0),(1,1))]
    res.update(B_A=b-a,D_C=d-c,D_B=d-b,interaction=d-c-b+a)
    res["initialization_interaction"]=res["law_single"]-res["scalar_single"]
    return res


def collect(k,n,info,diag,changed,table,activity,by,extra):
    v,signs=differences(table),differences(by)
    past=read("qvi-"+k+".json")
    gap=float(abs(table["old"]-past["prices"]["optional"]).max())
    ctrl=IDS[:,:,0,:].ravel()
    people={name:person(d)for name,d in signs.items()}
    for tag in ("law","scalar"):
        anchor=past["individual"][tag+"_primary"]
        actual=people[tag+"_diagonal"]
        require(abs(v[tag+"_diagonal"]-past["changes"][tag+"_primary"])<2.e-11 and
                max(abs(x-y)for x,y in zip(anchor,actual,strict=True))<2.e-11,"paired diagonal")
    require(gap<2.e-11 and past["n"]==n and past["missing"]==info[-1] and
            abs(table["optional"][ctrl]-table["cut"][ctrl]).max()<2.e-11,"anchors")
    return dict(dataset=k,n=n,groups=len(by["optional"]),gap=gap,missing=info[-1],changes=v,
        prices={name:x.tolist()for name,x in table.items()},activity=activity.tolist(),
        individual=people,physical=diag,changed=changed.tolist(),**extra)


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
    inputs=("qvi_bias_eval.py","qvi_bias_plans.py","bias-plans.json","qvi_eval.py","qvi_plans.py","qvi-plans.json","origin_eval.py","origin_plans.py","origin-plans.json",
          "late_eval.py","demand_eval.py","origin_population.py","lombard-trial.json","lombard-blind.json")
    refs={k:digest(k)for k in inputs}
    t=time.monotonic()
    units=prepare()
    old=earlier()
    sets=panels(Path(os.environ["GRID_ROOT"]))
    for k in (*NAMES,"first_lists"):
        dest=Path("bias-"+k+".json")
        src="qvi-"+k+".json"
        sources={**refs,src:digest(src)}
        if dest.exists():
            require(read(dest)["sources"]==sources,"resume")
            continue
        record=transfer(units,old)if k=="first_lists"else grid(units,old,k,*sets[k])
        require(all(digest(q)==h for q,h in sources.items()),"unchanged")
        dump(dest,dict(sources=sources,exploratory=True,**record))
        print(k,round(time.monotonic()-t,2),[round(float(record["changes"][tag]),7) for tag in
            ("law_single","law_double","law_cut","law_same","D_C","D_B")],flush=True)


if __name__=="__main__":
    run()
