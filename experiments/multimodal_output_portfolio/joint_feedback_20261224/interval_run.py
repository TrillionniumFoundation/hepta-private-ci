"""Evaluate immutable policies with interval uncertainty in nominally visible labels."""
from time import monotonic
import numpy as np
import torch

from interval_box import protect, layout, Q, check
from sure_edit import (choose,read,BOUNDS,Replay,file_hash,episode,output,peak,pricing,
                      summarize,compare,gross,SRC)

RADII = (0,2,8,32,128,255)
TARGETS = ("edit","signal")


def cases():
    return [k+str(r) for k in TARGETS for r in RADII]


def book(plans,counters):
    observed,_,trades,words,f,law,_=plans
    result=[]
    for h,mask in enumerate(layout()):
        lo,hi=BOUNDS[h]
        for k,(z,old,control,offers) in enumerate(trades[h]):
            keep={name:offers[name] for name in TARGETS}
            last=old
            for r in RADII:
                radius=r*((hi-lo)//255)
                a,c,b,settled=protect(z,observed[h][~mask],mask,keep,lo,hi,radius)
                check(0<=c<=last and b<=c,"nested uncertainty")
                if r==0:
                    check(c==b==old and np.array_equal(a,observed[h][~mask]),"exact")
                if r==255:
                    check(c==0 and np.array_equal(a,z[~mask]),"no information")
                last=c
                for name,(share,due,d) in settled.items():
                    case=name+str(r)
                    if not r:
                        check((share,due)==control[name][:2] and np.array_equal(d,control[name][2]),"baseline")
                    if r==255:
                        check(not d.any(),"no movement")
                    row=counters[case][h]
                    vals=(1,c,b,int(b<0),int(c>0),due,share,int(d.any()),int(share<Q))
                    for col,inc in zip(row,vals,strict=True):
                        row[col]+=int(inc)
                result.append((h,k,r,a,c,settled))
    return result, words, f, law


def audit(obj,j,plans):
    result,words,f,law=plans
    base,ref,errors,labels,text,old=episode(obj,j)
    check(np.array_equal(words,text) and np.array_equal(f,old) and np.array_equal(law,ref),"feedback")
    q={k:base.copy() for k in cases()}
    lower={k:np.zeros_like(base) for k in cases()}
    masks=layout()
    for h,k,r,y,c,items in result:
        mask=masks[h]
        e=errors[h][k]
        visible=y-labels[h][~mask]
        change=int(e[~mask]@e[~mask]-visible@visible)
        check(change>=c,"visible cost")
        err=e[mask]
        mode=h+1
        unit=len(mask)*(BOUNDS[h][1]-BOUNDS[h][0])**2
        active=SRC[:,mode]==k
        for name,(u,due,d) in items.items():
            case=name+str(r)
            v=err+d
            check(int(v@v-err@err)<=due<=c,"hidden cost")
            q[case][active,mode]=1.-int(visible@visible+v@v)/unit
            lower[case][active,mode]=(c-due)/unit
    out,limits={},{}
    for name,a in dict(base=base,**q).items():
        if name!="base":
            check(np.all(a-base>=lower[name]-2.e-15),"pointwise guarantee")
            margin=gross(lower[name])
            limits[name]=(float(margin.min()),float(margin[0]))
        out[name]=pricing(law,a)
        out[name]["initial"]=a[0].tolist()
    return out,limits


@torch.no_grad()
def run(w,source,model,dst,phase):
    start=monotonic()
    ref="sure-edit-"+phase+".json"
    files=["INTERVAL.md","interval_run.py","interval_box.py","test_interval.py","sure_edit.py",
           "sure_math.py","terminal-edit-training.json","blend-training.json","ticks-training.json",ref]
    dest=w/("interval-"+phase+".json")
    check(phase in ("training","evaluation") and not dest.exists(),"phase")
    prior=read(w/ref)
    check(all(file_hash(w/p)==h for p,h in prior["sources"].items()),"inputs")
    seed=read(w/"blend-training.json")["plans"]["signal_fixed_0"]["choices"][2]["units"]
    orders=read(w/"ticks-training.json")["decisions"]["signal_fixed_0"]["order"]
    path=w/"terminal-edit.npz"
    check(read(w/"terminal-edit-training.json")["edits"]==file_hash(path),"state")
    with np.load(path,allow_pickle=False) as data:
        edits=[data["plain2"+str(h)] for h in range(3)]
    obj=Replay(w,source,model,dst,phase)
    fields=("n","credit","copy","unsafe","funded","spent","share","moved","partial")
    counters={k:[dict.fromkeys(fields,0) for _ in range(3)] for k in cases()}
    frozen=[book(choose(obj,j,orders,seed,edits),counters) for j in range(8)]
    print("all orders fixed",phase,monotonic()-start,peak(),flush=True)
    data={k:[] for k in ["base"]+cases()}
    bounds={k:[] for k in cases()}
    for j,b in enumerate(frozen):
        rows,lower=audit(obj,j,b)
        for k,v in rows.items():
            data[k].append(v)
        for k,v in lower.items():
            bounds[k].append(v)
    summary={k:summarize(rows) for k,rows in data.items()}
    pairs=compare(data,summary)
    report={}
    for name in TARGETS:
        for r in RADII:
            k=name+str(r)
            metrics=("hard_fixed","hard_budget","hard_direct")
            if r in (0,255):
                old=prior["summaries"][name+"_sure" if r==0 else "base"]
                for key in metrics:
                    check(abs(summary[k][key]["ce"]-old[key]["ce"])<2.e-12,"endpoint price")
            limit=np.min(bounds[k],axis=0)
            delta=pairs[k]["contrast"]
            for j,section in enumerate(("tree","direct")):
                check(pairs[k][section]["worst"]+2.e-12>=limit[j]>=0,"value bound")
            report[k]=dict(credit=counters[k],limit=limit.tolist(),
                           ce=[summary[k][key]["ce"] for key in metrics],
                           worst=[delta[key]["worst"] for key in metrics],
                           gains=[delta[key]["change"] for key in metrics],
                           quality=pairs[k]["tree"]["quality_change"])
    obj.verify()
    output(dest,dict(sources={k:file_hash(w/k) for k in files},phase=phase,n=8,rows=report,
           seconds=monotonic()-start,peak_kib=peak(),radii=RADII,leaves=584))
