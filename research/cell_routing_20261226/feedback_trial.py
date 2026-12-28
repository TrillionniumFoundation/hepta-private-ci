"""Development-only choices, abstaining feedback simulation and paired evaluation."""
from fractions import Fraction as F
from statistics import median
from time import perf_counter_ns
import sys
import numpy as np

import feedback_metric as fm
import menu_direct
import rival_edit
from feedback_extension import B,H,R,Z,VERSION
from massive_data import ROOT,catalog,checked,unpack
from massive_panel import body,digest,order,require
from massive_prior import matrix
from menu_inputs import first,second,public
from menu_review import RESULT
from menu_trial import group

PANEL="0ee2d0982d38857951c054507617600dee39112c3c90a70ff2c72b63c23c9b91"
SAMPLES={"A":"8701a4fa0211ae1970980afdaa2caac5637258616f8a0a08cfdf941511119b31",
         "B":"b8bf300b5922d19b368fb2923b2d44557569d17ba03020135c5136fc5896378b"}
LIMIT=F(1,120)


def tasks():
    return first(),second(checked(ROOT/"menu_study.json",RESULT)["observations"])


def oracle(name,options):
    # Offline public simulation. The response exposes an offered index or abstention only.
    t=catalog().action[:len(options)] if name=="A" else np.array(public()[0]["labels"][0])
    require(len(t)==len(options) and name in ("A","B"),"feedback")
    rows,cols=np.where(options==t[:,None])
    require(len(set(rows))==len(rows),"unambiguous")
    choice=np.full(len(t),-1,int)
    choice[rows]=cols
    return choice


def sequence(t,width):
    offers=fm.presentations(t.x,t.p,width)
    k=t.p.shape[1]
    reply=oracle(t.name,offers) if width else np.full(len(offers),-1,int)
    selected=fm.confirmed(offers,reply,k)
    y,flags=fm.combine(t.y,t.sources,selected,k)
    return y,flags,dict(menu=width,offered=len(offers) if width else 0,choices=digest(offers.tolist()),
                        response=digest(reply.tolist()),accepted=int((reply>=0).sum()),
                        added=int(((t.sources==0)&(reply>=0)).sum()),total=int((flags>0).sum()),
                        classes=int(len(set(y[y>=0]))),rows=digest([y.tolist(),flags.tolist()]))


def train(t,width):
    y,flags,d=sequence(t,width)
    return (t.x[flags>0],y[flags>0],t.p),d


def build(t,inputs,entry):
    a=entry["controls"]
    models={kind:menu_direct.fit(kind,*inputs,a["menu"]) for kind in ("prior","ridge","bp","direct")}
    models["menu"]=models.pop("direct")
    models["bp16"]=models.pop("bp")
    models["rival"]=rival_edit.fit(*inputs,a["rival"])
    for kind,func in (("direct",fm.fit),("bp",fm.gradient)):
        row=entry[kind]["best"]
        m=func(*inputs,row["params"])
        action=m.act(t.dev)[0]
        require(digest(action.tolist())==row["actions"] and
                int((action==t.truth).sum())==row["hits"],"fresh fit")
        models[kind]=m
    return models


def freeze():
    choices={}
    for t in tasks():
        for width in (0,3):
            data,log=train(t,width)
            controls={k:fn(*data,t.dev,t.truth)["params"]
                      for k,fn in (("menu",menu_direct.select),("rival",rival_edit.select))}
            entry=dict(feedback=log,controls=controls,direct=fm.select(data,t.dev,t.truth,"metric"),
                       bp=fm.select(data,t.dev,t.truth,"bp"))
            models=build(t,data,entry)
            entry["development"]={k:int((m.act(t.dev)[0]==t.truth).sum()) for k,m in models.items()}
            choices[t.name+str(width)]=entry
    return dict(panel=PANEL,samples=SAMPLES,inputs=RESULT,choices=choices,sign_threshold=str(LIMIT))


def get(name):
    d=checked(ROOT/"feedback_panels.json",PANEL)
    require(d["previous"]==[H,B,R,Z] and d["encoder"]==VERSION,"provenance")
    data=d["panels"][name.lower()]
    sample=data["sample"]
    require(digest(sample)==SAMPLES[name],"indices")
    n=sample["count"]
    ids=[str(i) for i,k in sample["selection"]]
    labels=np.array([k for i,k in sample["selection"]])
    keep=np.array([v=="0" for v in sample["normalized"]])
    x=unpack(ROOT,"feedback_"+name.lower(),data["features"],(n,63),"i1",True)
    require(np.max(abs(x.astype(int)))<=124 and len(keep)==n and len(set(ids))==len(ids),"data")
    if name=="A":
        require(len(ids)==1131 and ids==sorted(ids,key=order) and n==11310 and keep.sum()==10941,"A")
        y=np.repeat(labels,10)
        scope=np.zeros((1131,10),bool)
        scope[:,:4]=True
        masks={"four":scope,"six":~scope}
    else:
        require(n==3000 and keep.sum()==2998 and np.array_equal(labels,np.repeat(np.arange(150),20)),"B")
        y=labels
        masks={"reserve":np.ones((150,20),bool)}
    return matrix(x),y,keep,masks


def paired(answers,y,mask):
    record=group(answers,y,mask)
    for row in record["effects"].values():
        row["meets"]=F(row["tail"])<=LIMIT
    return record


def verdict(row):
    tests=[row[v] for v in ("four","six","reserve")]
    net=[r["effects"]["bp"] for r in tests]
    return dict(counts=all(r["noninferior_counts"] for r in tests) and net[-1]["gain"]>0
                and max(v["gain"] for v in net[:2])>0,signs=all(v["meets"] for v in net))


def evaluate(pin):
    d=checked(ROOT/"feedback_frozen.json",pin)
    require(freeze()==d,"development identity")
    out={}
    for width in (0,3):
        complete={}
        clean={}
        actions={}
        for t in tasks():
            key=t.name+str(width)
            data,log=train(t,width)
            require(log==d["choices"][key]["feedback"],"sealed feedback")
            models=build(t,data,d["choices"][key])
            x,y,keep,masks=get(t.name)
            a={k:m.act(x)[0] for k,m in models.items()}
            actions[t.name]={k:digest(v.tolist()) for k,v in a.items()}
            for k,mask in masks.items():
                complete[k]=paired(a,y,mask)
                clean[k]=paired(a,y,mask&keep.reshape(mask.shape))
        check=[verdict(v) for v in (complete,clean)]
        out[str(width)]=dict(all=complete,clean=clean,actions=actions,gates=check,
                             pass_both=all(v["counts"] and v["signs"] for v in check))
    return dict(frozen=pin,old_gate_changed=False,promotion=False,sign_threshold=str(LIMIT),results=out)


def bench(pin):
    d=checked(ROOT/"feedback_frozen.json",pin)
    cases={}
    for t in tasks():
        for width in (0,3):
            key=t.name+str(width)
            entry=d["choices"][key]
            data,log=train(t,width)
            require(entry["feedback"]==log,"same inputs")
            timing={"bp":[],"direct":[]}
            search={"bp":[],"direct":[]}
            for i in range(-2,31):
                pair=[("bp",fm.gradient),("direct",fm.fit)]
                for method,func in (pair if i%2==0 else pair[::-1]):
                    best=entry[method]["best"]
                    start=perf_counter_ns()
                    m=func(*data,best["params"])
                    fit_ns=perf_counter_ns()-start
                    pred=m.act(t.dev)[0]
                    all_ns=perf_counter_ns()-start
                    require(digest(pred.tolist())==best["actions"],"same fitted predictions")
                    if i>=0:
                        timing[method].append([fit_ns,all_ns])
            for i in range(3):
                pair=[("bp","bp"),("direct","metric")]
                for method,name in (pair if i%2==0 else pair[::-1]):
                    start=perf_counter_ns()
                    record=fm.select(data,t.dev,t.truth,name)
                    elapsed=perf_counter_ns()-start
                    require(entry[method]==record,"same search")
                    search[method].append(elapsed)
            medians={k:[median(v) for v in zip(*timing[k],strict=True)]+[median(search[k])] for k in timing}
            cases[key]=dict(chosen=timing,grid=search,median_ns=medians)
    return dict(frozen=pin,cases=cases)


if __name__=="__main__":
    call={"freeze":freeze,"evaluate":evaluate,"bench":bench}[sys.argv[1]]
    sys.stdout.buffer.write(body(call(*sys.argv[2:]))+b"\n")
