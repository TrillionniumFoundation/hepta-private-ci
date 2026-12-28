"""Paired outcomes and interleaved fit/readout timing after WIDE_PLAN.md."""
from fractions import Fraction as F
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np

from massive_data import checked
from massive_panel import body,digest,require
from menu_direct import winner
from menu_trial import compare
from wide_choose import FEEDBACK,SOURCE,cases
from wide_edit import direct,gradient,unit
from wide_source import pin

CHOICE="25eb2b326fc819266fb8610d03175d17506e23669ac76f74cec4b317a406cd2c"
LIMIT=F(1,140)


def held(folder,key,origin,cert):
    tag=key[0].lower()
    meta=cert[tag]
    with np.load(folder/(tag+".npz"),allow_pickle=False) as f:
        z,y,keep=f["x"],f["y"],f["flags"]
    n=meta["count"]
    require(z.shape==(n,384) and keep.shape==y.shape==(n,) and keep.dtype==bool
            and np.issubdtype(y.dtype,np.signedinteger) and int(keep.sum())==meta["clean"]
            and digest(y.tolist())==meta["labels"] and digest(keep.tolist())==meta["flags"]
            and pin(z)==meta["features"],"held rows")
    if tag=="a":
        require(n==16000 and (y.reshape(-1,10)==y[::10,None]).all() and
                0<=y.min()<=y.max()<60,"A")
        four=(np.arange(n)%10)<4
        panels={"four":four,"six":~four}
        group=np.arange(n)//10
    else:
        k=150 if tag=="b" else 77
        require(n==(1152 if tag=="b" else 3080) and set(y.tolist())==set(range(k)),"BC")
        panels={tag:np.ones(n,dtype=bool)}
        group=y
    return unit(z-origin),y,keep,panels,group


def assess(actions,y,mask,group):
    count=np.bincount(group)
    require(len(mask)==len(y)==len(group) and mask.dtype==bool and min(count)>0,"cluster structure")
    idx=np.argsort(group,kind="stable")
    positions=np.arange(len(y),dtype=int)-np.repeat(count.cumsum()-count,count)
    hits={}
    for label,result in actions.items():
        require(result.shape==y.shape,"actions")
        h=np.zeros((len(count),int(max(count))),dtype=bool)
        h[group[idx],positions]=((result==y)&mask)[idx]
        hits[label]=h
    effects={k:compare(hits["edit"],v) for k,v in hits.items() if k!="edit"}
    for r in effects.values():
        r["meets"]=F(r["tail"])<=LIMIT
    gate=effects["bp"]["gain"]>0 and effects["bp"]["meets"] and min(
        effects[k]["gain"] for k in ("fixed","prior"))>=0
    return dict(gate=gate,n=int(mask.sum()),clusters=len(count),
            active_clusters=len(set(group[mask])),hits={k:int(z.sum()) for k,z in hits.items()},
            effects=effects)


def memory(edit,net):
    # Common name matrix and class counts omitted. Optimizer state is not used by inference.
    extra=(edit.classes,edit.start,edit.vectors,edit.w,edit.factor)
    return dict(edit=sum(v.nbytes for v in extra),bp=sum(v.nbytes for v in net.net.params))


def predict(fit,x,params):
    rho,beta,mix=params["edit"]
    a=direct(*fit,params["edit"])
    b=gradient(*fit,params["bp"])
    results={"edit":a.act(x),"bp":b.act(x),"prior":winner(x@fit[2].T),
            "fixed":direct(*fit,(0.,1.,0.)).act(x),"linear":direct(*fit,(0.,beta,mix)).act(x)}
    require(rho or np.array_equal(results["linear"],results["edit"]),"zero interaction")
    return results,memory(a,b)


def timing(fit,x,params):
    subset=x[:256]
    rows={"edit":[],"bp":[]}
    methods=[("edit",direct),("bp",gradient)]
    pred={}
    for i in range(-2,31):
        for name,fn in (methods if i%2==0 else reversed(methods)):
            before=perf_counter_ns()
            model=fn(*fit,params[name])
            middle=perf_counter_ns()
            a=model.act(subset)
            end=perf_counter_ns()
            require(before<middle<end and np.array_equal(a,pred.setdefault(name,a)),"timing")
            if i>=0:
                rows[name].append([middle-before,end-before])
            del model
    med={k:list(map(median,zip(*v,strict=True))) for k,v in rows.items()}
    return dict(raw_ns=rows,median_ns=med,faster=all(a<b for a,b in zip(med["edit"],med["bp"],strict=True)),
                actions={k:digest(v.tolist()) for k,v in pred.items()})


def run(mode,folder,old,choice,test,pin_test):
    require(mode in ("evaluate","time"),"mode")
    config=checked(choice,CHOICE)
    cert=checked(test/"wide_hold.json",pin_test)
    require((config["source"],config["previous"])==(SOURCE,FEEDBACK),"inputs")
    output={}
    for case,fit,dev,truth,origin in cases(folder,old):
        if case=="C10":
            params=config["C10"]
        else:
            rows=config["choices"][case]["best"]
            params={k:r["params"] for k,r in rows.items()}
            for label,fn in (("edit",direct),("bp",gradient)):
                z=fn(*fit,params[label]).act(dev)
                require(digest(z.tolist())==rows[label]["actions"],"development pin")
        x,y,keep,groups,clusters=held(test,case,origin,cert)
        if mode=="time":
            output[case]=timing(fit,x,params)
        else:
            a,memory_bytes=predict(fit,x,params)
            scores={}
            for label,mask in groups.items():
                scores[label]={"all":assess(a,y,mask,clusters),"clean":assess(a,y,mask&keep,clusters)}
            output[case]=dict(panels=scores,params=params,memory_bytes=memory_bytes,
                 actions={k:digest(v.tolist()) for k,v in a.items()},
                 first256={k:digest(a[k][:256].tolist()) for k in ("bp","edit")})
        print(case,"checked",file=sys.stderr,flush=True)
    return dict(mode=mode,choice=CHOICE,held=pin_test,threshold=str(LIMIT),cases=output)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(sys.argv[1],*map(Path,sys.argv[2:-1]),sys.argv[-1]))+b"\n")
