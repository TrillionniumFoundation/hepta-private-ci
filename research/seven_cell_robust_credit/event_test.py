"""Test the frozen gates without changing the four within-family B choices."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from event_data import sample,inputs
from event_kernel import Native
from event_fit import FAMILIES, Targets, choices,forward,ident,pins,price
from replay import read,same,HERE,digest

LOCK="768104bd29c2aae42006d4cd68a4830686066ac1539447a383410efcd09fb106"


def bounds(x,history,reference,radius):
    tv=sum(abs(x[i]-x[i-1]) for i in range(1,len(x)))
    writes=sum(row[3] for row in history)-1
    peaks=[max(abs(row[j]-ref[j]) for row,ref in zip(history,reference,strict=True)) for j in range(3)]
    if max(peaks)>radius or (radius+1)*writes>tv:
        raise ValueError("outside tracking envelope")
    return dict(radius=radius,writes=writes,variation=tv,maxima=peaks,steps=len(x)-1)


def one(api,root,key,frozen):
    x,truth,info=sample(root,key,"test")
    b,n=info["b"],info["n"]
    same({k:info[k] for k in frozen["info"] if k!="clipped"},
         {k:v for k,v in frozen["info"].items() if k!="clipped"},"partition")
    scale=F(frozen["normalizer"])
    score=Targets(truth)
    sources={}
    options=choices(x,info)
    rows={}
    for family in FAMILIES:
        plan=frozen["choices"][family]
        choice=plan["option"]
        same(choice,options[family][plan["slot"]],"locked candidate")
        pred,costs,_,extra=forward(api,x,info,choice,plan["weights"])
        same(ident(pred[:b]),plan["prediction"],"past prefix")
        loss=score.loss(pred,b,n)
        rate=price(costs,b,n)
        rows[family]=(loss/scale,loss/scale+rate/200)
        sources[family]=dict(loss=float(loss),rate=float(rate),scaled=[float(v) for v in rows[family]],
                             prediction=ident(pred[b:n-4]),calls=sum(costs[b:n-4]))
        if extra:
            state,signature=extra
            sources[family].update(writes=sum(t[3] for t in state[b:n-4]),register=signature)
            if family=="event":
                reference=forward(api,x,info,["every",1,choice[2]],plan["weights"])[3][0]
                check=bounds(x,state,reference,choice[1])
    return dict(info=info,positions=n-b-4,checks=check,choice=frozen["winner"],scores=sources),rows


def evaluate(api,root):
    same(digest(HERE/"event_lock.json"),LOCK,"committed A+B")
    frozen=read("event_lock.json")
    same(pins(),frozen["code"],"fixed implementation")
    observed={}
    data=[]
    for key in inputs():
        src,measures=one(api,root,key,frozen["sources"][key])
        observed[key]=src
        measures["winner"]=measures[src["choice"]]
        data.append(measures)
    summary={}
    for stage,j in (("free",0),("priced",1)):
        average={k:float(sum(row[k][j] for row in data)/len(data)) for k in data[0]}
        vs={}
        for k in FAMILIES[:-1]:
            delta=[row["event"][j]-row[k][j] for row in data]
            mean=sum(delta)/len(delta)
            wins=sum(v<0 for v in delta)
            vs[k]=dict(delta=float(mean),win=wins,tie=delta.count(0),
                       pass_both=wins>=8 and mean<0,worst=float(max(delta)))
        summary[stage]=dict(average=average,versus=vs)
    return dict(lock=LOCK,code=digest(Path(__file__)),calls_including_shadow=api.count,
                passed=all(v["pass_both"] for v in summary["priced"]["versus"].values()),
                positions=sum(v["positions"] for v in observed.values()),sources=observed,summary=summary)


def main(root,reg,temporal,gate,out):
    api=Native(reg,temporal,gate)
    try:
        report=evaluate(api,root)
        with out.open("x") as f:
            json.dump(report,f,sort_keys=True,indent=2)
            f.write("\n")
        print(report["summary"],report["positions"])
    finally:
        api.close()


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
