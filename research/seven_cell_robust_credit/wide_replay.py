"""Retrospective sensitivity to saturation on four sources. Never changes prior records."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from coupled_inputs import BASE
from coupled_int import DELAYS, Q, Step, W, trunc
from evaluate import require
import lineage
from mix_raw import obs
from mix_study import source
from replay import digest,read,same
from wide_state import advance,check


def trajectory(seq,model,step):
    m,w=model
    states=advance(seq,m,step)
    return [[u+trunc((states[i][j]-u)*w[j],W) for i,u in enumerate(seq)] for j in range(2)]


def validation(forecast,y,a,b):
    return sum(F(sum((forecast[j][t]-y[t+h])**2 for t in range(a,b-h)),4*(b-h-a)*Q*Q)
               for j,h in enumerate(DELAYS))


def future(forecast,truth,b):
    return sum(sum((F(forecast[j][t],Q)-truth[t+h])**2 for t in range(b,len(truth)-h))
               /(4*(len(truth)-b-h)) for j,h in enumerate(DELAYS))


def assess(seq,wide,truth,a,b,start,step,pick):
    model=lineage.fit_parent(seq[:b],a,start,step,pick)
    bank=model["candidates"]
    candidates={key:trajectory(wide[:b],m,step) for key,m in bank.items()}
    result={}
    for k in (0,3):
        winner=str(model["chosen"][str(k)])
        keys=["-1",*map(str,lineage.slots(k))]
        # Use the same integer comparisons and partition definition as the original lineage.
        def cost(key):
            left,right=F(0),F(0)
            for j,h in enumerate(DELAYS):
                n=b-a-h
                values=[(candidates[key][j][t]-wide[t+h])**2 for t in range(a,b-h)]
                left+=F(sum(values[:n//2]),4*n*Q*Q)
                right+=F(sum(values[n//2:]),4*n*Q*Q)
            same(left+right,validation(candidates[key],wide,a,b),"partitions")
            return [left,right]
        new,_=pick.choose([(idx,cost(idx)) for idx in keys],0)
        old=trajectory(seq,bank[winner],step)
        opened=trajectory(wide,bank[winner],step)
        trial=trajectory(wide,bank[new],step)
        restricted=[F(y,Q) for y in seq]
        result[str(k)]=dict(old_slot=int(winner),wider_slot=int(new),
                old_score=float(future(old,restricted,b)),raw_old=float(future(old,truth,b)),
                raw_wide_same_slot=float(future(opened,truth,b)),
                raw_wide_new_B=float(future(trial,truth,b)))
    return dict(comparison=result,
        latest_old=float(future([seq,seq],truth,b)),latest_wide=float(future([wide,wide],truth,b)))


def main(csv,lib,picker):
    step,pick=Step(lib),lineage.Choice(picker)
    boundaries=check(step)
    sources={}
    totals=dict(sources=0,saturated_B=0,saturated_C=0)
    for group in ("D","E","F","G"):
        root=csv/("timeSeriesDataSets" if group!="G" else "fpp2")
        names=lineage.SOURCES[group] if group!="G" else list(read("mix_inputs.json"))
        for name in names:
            seq,meta=lineage.get(root,group,name) if group!="G" else source(root,name)
            a,b=meta["a"],meta["b"]
            actual=obs(root/(name+("_ts.csv" if group!="G" else ".csv")),a)
            wide=[(2*u*Q+1)//2 for u in actual]
            same([min(4*Q,max(-4*Q,v)) for v in wide],seq,"source rounding")
            require(max(map(abs,wide))<=12*Q,"scope")
            totals["sources"]+=1
            if seq==wide:
                continue
            same(seq[:a],wide[:a],"same fit")
            before=sum(x!=y for x,y in zip(seq[:b],wide[:b],strict=True))
            after=sum(x!=y for x,y in zip(seq[b:],wide[b:],strict=True))
            totals["saturated_B"]+=before
            totals["saturated_C"]+=after
            starts=[assess(seq,wide,actual,a,b,m,step,pick) for m in BASE]
            sources[name]=dict(group=group,maximum=float(max(actual)),clipped=[before,after],starts=starts)
    return dict(coverage=totals,affected=sources,calls=step.calls,choices=pick.calls,boundaries=boundaries,
                core=digest(lib),method=digest(Path(__file__).with_name("wide_state.py")))


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
