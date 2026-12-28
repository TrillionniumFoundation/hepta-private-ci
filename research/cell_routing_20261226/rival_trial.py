"""Pre-specify the development choice independently of any reserve coordinates."""
from statistics import median
import sys
from time import perf_counter_ns
import numpy as np

from massive_data import ROOT,checked,unpack
from massive_panel import body,digest,order,require
from massive_prior import matrix
from menu_inputs import first,second
from menu_review import RESULT
from menu_trial import development,group
from paired_extension import B,H,VERSION
import rival_edit as rival

PANEL={"a":"acd3262adf38c96fe785e03d15a39e1acaffdb003a0f480c719e22105351e89d",
       "b":"79411ddbed981c4b0023d5b25439193468b25b194128d8570e6316ab1e4eb54b"}


def freeze():
    old=checked(ROOT/"menu_study.json",RESULT)
    tasks=first(),second(old["observations"])
    chosen={}
    heads={}
    for task,record in zip(tasks,old["development"],strict=True):
        desc,models=development(task)
        require(record==desc,"control development")
        train=task.examples()
        selected=rival.select(*train,task.dev,task.truth)
        edit=rival.fit(*train,selected["params"])
        actions=edit.act(task.dev)[0]
        require(int((actions==task.truth).sum())==selected["prior"]+selected["gain"],"fitted")
        chosen[task.name]=dict(search=selected,development=digest(actions.tolist()))
        heads[task.name]={**models,"rival":edit}
    return dict(selections=chosen,controls=RESULT,manifest=PANEL),heads,tasks


def get(row,name):
    d=row["sample"]
    require(digest(d)==PANEL[name],"selected indices")
    sel=d["selection"]
    n=d["count"]
    clean=np.array([t=="0" for t in d["normalized"]])
    x=unpack(ROOT,"reserve_"+name,row["features"],(n,63),"i1",True)
    require(np.max(abs(x.astype(int)))<=124 and len(clean)==n,"data")
    ids=[str(i) for i,_ in sel]
    y=np.array([k for i,k in sel])
    require(len(set(ids))==len(ids),"id multiplicity")
    if name=="a":
        require(ids==sorted(ids,key=order) and n==2240 and len(ids)==224 and clean.sum()==2204,"A")
        y=np.repeat(y,10)
    else:
        require(n==3000 and np.all(clean) and np.array_equal(y,np.repeat(np.arange(150),20)),"B")
    return matrix(x),y,clean


def evaluate(pin,frozen):
    manifest,models,_=freeze()
    require(manifest==checked(ROOT/"rival_frozen.json",frozen),"same dev selection")
    data=checked(ROOT/"reserve_panels.json",pin)
    require(data["previous"]==[H,B] and data["encoder"]==VERSION,"coordinate origins")
    out={}
    for name,arms in models.items():
        x,y,clean=get(data["panels"][name.lower()],name.lower())
        pred={("direct" if k=="rival" else "previous" if k=="direct" else k):v.act(x)[0]
              for k,v in arms.items()}
        if name=="A":
            mask=np.zeros((224,10),bool)
            mask[:,:4]=True
            masks={"four":mask,"six":~mask}
        else:
            masks={"reserve":np.ones((150,20),bool)}
        for label,mask in masks.items():
            out[label]=group(pred,y,mask)
            out[label+"_clean"]=group(pred,y,mask & clean.reshape(mask.shape))
        out[name+"_actions"]={k:digest(v.tolist()) for k,v in pred.items()}
    panels=[out[k] for k in ("four","six","reserve")]
    effects=[v["effects"]["bp"] for v in panels]
    quality=(all(v["noninferior_counts"] for v in panels) and effects[2]["gain"]>0 and
             max(v["gain"] for v in effects[:2])>0)
    return dict(inputs=pin,selection=frozen,results=out,quality=quality,
                support=all(v["meets"] for v in effects),direct="rival",previous="menu_direct")


def benchmark(frozen):
    from menu_direct import fit
    manifest,_,tasks=freeze()
    require(manifest==checked(ROOT/"rival_frozen.json",frozen),"same dev selection")
    output={}
    for task in tasks:
        train=task.examples()
        start=perf_counter_ns()
        selected=rival.select(*train,task.dev,task.truth)
        search=perf_counter_ns()-start
        params=selected["params"]
        times={"rival":[],"bp":[]}
        for j in range(-4,31):
            for k in (("bp","rival") if j%2 else ("rival","bp")):
                t0=perf_counter_ns()
                head=rival.fit(*train,params) if k=="rival" else fit("bp",*train,None)
                t1=perf_counter_ns()
                pred,score=head.act(task.dev)
                t2=perf_counter_ns()
                require(np.isfinite(score).all() and pred.shape==task.truth.shape,"score")
                if j>=0:
                    times[k].append([t1-t0,t2-t1,t2-t0])
        output[task.name]=dict(ns=times,selection_ns=search,
                               median={k:list(map(median,zip(*v))) for k,v in times.items()})
    return output


if __name__=="__main__":
    mode,*args=sys.argv[1:]
    require((mode,len(args)) in (("freeze",0),("evaluate",2),("bench",1)),"mode")
    record={"freeze":lambda:freeze()[0],"evaluate":evaluate,"bench":benchmark}[mode](*args)
    sys.stdout.buffer.write(body(record)+b"\n")
