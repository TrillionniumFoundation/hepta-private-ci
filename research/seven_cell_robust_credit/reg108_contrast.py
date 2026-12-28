"""Use a single missing bit for each task by model across all policies and contrasts."""
import json,sys
from pathlib import Path
from collections import Counter
from fractions import Fraction
from lineage_source import wire,digest,check


def load(k):
    return json.loads(Path("reg108_"+k+".json").read_bytes())


Q=2**24
D=Q**2
R="inherit"
CROSS={
    "H_when_U":{R:1,"zeroH":-1},
    "H_alone":{"zeroU":1,"zeroBoth":-1},
    "U_when_H":{R:1,"zeroU":-1},
    "U_alone":{"zeroH":1,"zeroBoth":-1},
    "interaction":{R:1,"zeroU":-1,"zeroH":-1,"zeroBoth":1}
}


def simplify(terms,y):
    # Keep the constant term and every coefficient, then optimize once per unknown label.
    low=high=value=0
    for (m,i),(a,b) in terms.items():
        v=y[m][i]
        if v=="-":
            low+=a+min(0,b)
            high+=a+max(0,b)
        else:
            z=a+b*int(v)
            low+=z
            high+=z
            value+=z
    return [low,high],value


def contrast(weights,models,series,picks,y,pos,common):
    predictions={}
    reward={}
    observed=accuracy=0
    check(sum(weights.values())==0)
    for j,i in enumerate(pos):
        if j<23:continue
        signed=Counter()
        for k,mult in weights.items():
            signed[picks[k][j]]+=mult
        for m in models:
            reward[m,i]=(0,signed[m])
            if i in common:accuracy+=signed[m]*int(y[m][i])
            if not set(weights)<=set(series):continue
            ps=[(v,series[k][m]["guesses"][j]) for k,v in weights.items()]
            a=-sum(v*p*p for v,p in ps)
            b=2*Q*sum(v*p for v,p in ps)
            predictions[m,i]=(a,b)
            if i in common:
                observed+=a+b*int(y[m][i])
    return [observed,accuracy,simplify(predictions,y)[0],simplify(reward,y)[0]]


def run():
    frame=load("frame")
    results=load("score")
    cost=load("clock")
    data=load("revealed")
    check(digest(data)==load("mask")["seal"])
    panels={k:load(k)["models"] for k in cost}
    pos=[]
    offset=0
    baseline=[]
    for sizes in frame["calendar"]:
        stop=offset+sum(sizes)
        earlier=[i for i in range(stop-sizes[-1]-sizes[-2]) if i not in pos]
        estimates=[]
        for s in data:
            all_y=[int(s[i]) for i in earlier if s[i] in "01"]
            estimates.append(Fraction(sum(all_y),len(all_y)) if all_y else Fraction(1,2))
        baseline.extend([estimates]*sizes[-1])
        pos.extend(range(stop-sizes[-1],stop))
        offset=stop
    check(len(pos)==184 and offset==731)
    report={}
    for tag,models in (("primary",[2,3,4,5,7]),("extra",[0,1,6,8])):
        prev=results[tag]
        common={i for i in pos if all(data[m][i]!="-" for m in models)}
        check([sum(i in common for i in pos[j:j+23]) for j in range(0,184,23)]==prev["common"])
        picks={k:[min(models,key=lambda m:(-row[m]["guesses"][j],m)) for j in range(184)]
               for k,row in panels.items()}
        picks["historical"]=[max(models,key=lambda m:row[m]) for row in baseline]
        for m in models:picks["only"+str(m)]=[m]*184
        def study(w):
            return contrast(w,models,panels,picks,data,pos,common)
        for k in picks:
            if k==R:continue
            loss,hits,limits,action=study({R:1,k:-1})
            if k in panels:
                check(loss==prev["score"][k]["loss"]-prev["score"][R]["loss"])
                check(limits==prev["score"][k]["full"])
            check(hits==prev["action"][R]["success"]-prev["action"][k]["success"])
            check(action==prev["action"][k]["full"])
        report[tag]={"paired":len(picks)-1,"cross":{k:study(w) for k,w in CROSS.items()}}
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
