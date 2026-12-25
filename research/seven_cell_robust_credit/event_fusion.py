"""Countercheck the joint update and time the published numerical subpaths."""
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import median
import sys
import time

from event_data import inputs,sample
from event_fit import FAMILIES,choices,apply,ident
from event_kernel import stream
from event_test import LOCK
from fused_step import Joined,boundaries,run
from replay import read,HERE,digest,same

ACTIVE=FAMILIES[1:]


def compare(api,x,option,locked=None):
    base,proof=stream(api,x,*option)
    actual,returned=run(api,x,option,True)
    same(returned,proof,"all actual MEM frames")
    same([row[:4] for row in actual],[row[:4] for row in base],"joint state and action")
    same(run(api,x,option,False),(base,proof),"timing control")
    if locked is not None:
        same(proof,locked,"historical MEM sequence")
    return actual


def verify(api,root):
    same(digest(HERE/"event_lock.json"),LOCK,"selection pin")
    same(digest(HERE/"event_score.json"),"09744f2005c2465cc5bbd769729944583c76356ded6e6a24d57f08709a6eefac","score")
    frozen=read("event_lock.json")["sources"]
    future=read("event_score.json")["sources"]
    done=steps=0
    total={k:0 for k in ACTIVE}
    shift={k:[] for k in ACTIVE}
    tasks=[]
    for name in inputs():
        ab,_,abinfo=sample(root,name,"fit")
        opts=choices(ab,abinfo)
        selected=frozen[name]["choices"]
        for key in ACTIVE:
            chosen=selected[key]
            for i,option in enumerate(opts[key]):
                compare(api,ab,option,chosen["register"] if i==chosen["slot"] else None)
                done+=1
                steps+=len(ab)-1
        x,_,info=sample(root,name,"test")
        b,n=info["b"],info["n"]
        results=future[name]["scores"]
        for key in ACTIVE:
            option=selected[key]["option"]
            state=compare(api,x,option,results[key]["register"])
            pred=apply(x,[[1<<24,y-z,y-m] for y,(m,z,_,_,_) in zip(x,state,strict=True)],
                       selected[key]["weights"])
            same(ident(pred[b:n-4]),results[key]["prediction"],"unchanged C forecasts")
            calls=sum(row[4] for row in state[b:n-4])
            saved=results[key]["calls"]-calls
            same(saved,(n-4-b)*(1+(key=="event")),"call reduction")
            total[key]+=calls
            shift[key].append(results[key]["scaled"][0]+float(F(calls,200*(n-b-4))))
            tasks.append((x,option))
    same(total,dict(every=6535,periodic=4807,event=5285),"budget hypotheses")
    return dict(ab_paths=done,ab_steps=steps,c_paths=len(tasks),c_calls=total,
                average={k:sum(v)/len(v) for k,v in shift.items()}),tasks


def times(api,tasks):
    result={False:[],True:[]}
    pins=None
    for j in range(10):
        for joint in ([False,True] if j%2==0 else [True,False]):
            start=time.perf_counter_ns()
            obs=[run(api,x,choice,joint)[1] for x,choice in tasks]
            duration=time.perf_counter_ns()-start
            if pins is None:
                pins=obs
            same(obs,pins,"timing run MEM receipts")
            result[joint].append(duration)
    old,new=result[False],result[True]
    return dict(separate_ns=old,joint_ns=new,
                median_ns=[median(old),median(new)],joint_faster=sum(b<a for a,b in zip(old,new,strict=True)),
                median_paired_ratio=median([a/b for a,b in zip(old,new,strict=True)]),
                lengths=[len(x) for x,_ in tasks],native_receipts=ident(pins))


def main(root,reg,temporal,gate,joined,out,*,measure):
    api=Joined(reg,temporal,gate,joined)
    try:
        info=dict(cases=boundaries(api),loaded=api.text,
                  code={p:digest(HERE/p) for p in ("event_step.hepta","fused_step.py","event_fusion.py",
                                                   "event_fused.json","event_kernel.py")})
        detail,tasks=verify(api,root)
        report=dict(**info,**detail)
        if measure:
            report["time"]=times(api,tasks)
        with out.open("x") as f:
            json.dump(report,f,sort_keys=True,indent=2)
            f.write("\n")
        print(detail)
        if measure:
            print(report["time"]["median_ns"],report["time"]["joint_faster"])
    finally:
        api.close()


if __name__=="__main__":
    args=sys.argv[1:]
    measure=args[-1]=="--time"
    if measure:
        args.pop()
    main(*(Path(x).resolve() for x in args),measure=measure)
