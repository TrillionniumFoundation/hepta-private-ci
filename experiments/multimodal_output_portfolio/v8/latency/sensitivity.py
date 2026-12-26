"""Exact breakpoints for the measured test clocks. This sensitivity analysis is post-protocol."""
from pathlib import Path
import json
import math
from itertools import pairwise
from control import GAMMA,STAGES,entry,causal,finishes,EXPIRY


def choices(groups,plan,budget):
    paths={name:[entry(g,j) for g in groups] for j,name in enumerate(STAGES)}
    for rule in ('median','worst'):
        paths[rule]=[entry(g,causal(g,plan[rule],budget)) for g in groups]
    return paths


def lines(paths,budget):
    # Unnormalised affine forms a+b*exp(gamma*penalty) for the fixed admission rules.
    return {k:(sum(v[2] for v in rows if v[1]<=budget),sum(v[1]>budget for v in rows))
            for k,rows in paths.items()}


def envelope(groups,plan,budget):
    law=lines(choices(groups,plan,budget),budget)
    result={}
    for k,(a,b) in law.items():
        lo,hi=1.,math.inf
        for x,y in law.values():
            if b==y:
                if a>x:
                    hi=0
            elif b<y:
                lo=max(lo,(a-x)/(y-b))
            else:
                hi=min(hi,(x-a)/(b-y))
        if hi>=lo:
            result[k]=[round(math.log(lo)/GAMMA,9),
                       None if math.isinf(hi) else round(math.log(hi)/GAMMA,9)]
    return result


def risks(groups,plan,budget):
    law=lines(choices(groups,plan,budget),budget)
    return {k:math.log((a+b*math.exp(EXPIRY*GAMMA))/len(groups))/GAMMA for k,(a,b) in law.items()}


def compare(groups,plan):
    lo,hi=plan['deadlines_ns'][0],plan['deadlines_ns'][-1]
    knots={lo,hi}
    for g in groups:
        knots.update(finishes(g))
        elapsed=0
        for k in (0,1):
            elapsed+=g['stages'][k]['compute_ns']
            for label in ('median','worst'):
                knots.add(elapsed+plan[label][k])
    knots=sorted(t for t in knots if lo<=t<=hi)
    values=[risks(groups,plan,t) for t in knots]
    report={}
    for policy in ('median','worst'):
        win,tie,loss=0,0,0
        gap=[]
        for (start,stop),r in zip(pairwise(knots),values[:-1],strict=True):
            delta=r[policy]-min(r[k] for k in STAGES)
            gap.append(delta)
            if abs(delta)<=1e-12:
                tie+=stop-start
            elif delta<0:
                win+=stop-start
            else:
                loss+=stop-start
            assert risks(groups,plan,stop-1)==r
        assert win+tie+loss==hi-lo
        jumps=[b[policy]-a[policy] for a,b in pairwise(values)]
        ix=max(range(len(jumps)),key=jumps.__getitem__)
        report[policy]=dict(better_equal_worse_ms=[round(x/1e6,6) for x in (win,tie,loss)],
            minmax_delta=[round(x,9) for x in (min(gap),max(gap))],
            upward_steps=sum(x>1e-12 for x in jumps),
            largest_upward=dict(at_ns=knots[ix+1],before=round(values[ix][policy],9),
                                 after=round(values[ix+1][policy],9)))
    return dict(intervals=len(knots)-1,policies=report,
                penalty_intervals=[envelope(groups,plan,d) for d in plan['deadlines_ns']])


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    r=json.loads(Path(__file__).with_name('traces.json').read_text())
    print(json.dumps(compare(r['external']+r['replica'],r['plan']),indent=1))
