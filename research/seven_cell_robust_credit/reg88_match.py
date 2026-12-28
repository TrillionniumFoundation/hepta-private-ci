"""Post-hoc finite decision audit. All fitting is prefix-only. Unseen C is for scoring."""
from collections import Counter
from fractions import Fraction as F
from math import prod
import sys
from lineage_source import check,wire,digest
from reg84_calendar import read
from reg84_cases import CAL,data
from reg88_core import Q,LEVELS,WEIGHTS,PROJECTS,LIMIT,bounds,suggest,stats,classes,context,plausible


def posterior(hist,sizes,j):
    # Prior uniform on the total K in each project. Each ordered pattern has this mass.
    total=F(0)
    for g,n in enumerate(sizes):
        if not n:
            continue
        m,u=hist[g]
        a,b=1+u,1+m-u
        mass=[prod(range(a,a+s))*prod(range(b,b+4-s)) for s in range(5)]
        terms=classes(context(hist,g,j))
        total+=F(n*sum(i*x for i,x in zip(mass,terms,strict=True)),prod(range(m+2,m+6))*Q*Q)
    return total/sum(sizes)


def choose(blocks):
    # This function receives tuples of A,B1,B2, without C.
    check(all(len(t)==3 for batch in blocks for g,t in batch))
    amounts=[[sum(h==g for h,t in batch) for g in range(len(PROJECTS))] for batch in blocks]
    n=[4*sum(x) for x in zip(*amounts,strict=True)]
    strict=bayes=2
    history=[]
    for j in range(1,4):
        hist=stats(blocks[:j])
        m=amounts[j]
        intervals=bounds(hist,n,m,strict)
        post=[posterior(hist,m,z) for z in LEVELS]
        first=suggest(strict,intervals)
        second=min([z for z in LEVELS if abs(z-bayes)<=1],key=lambda z:(post[z],z!=bayes,z))
        widths=[len(plausible(n[g],*hist[g])) for g in range(len(n))]
        history.append(dict(old=[strict,bayes],next=[first,second],widths=widths,
                            intervals={str(k):[str(x),str(y)] for k,(x,y) in intervals.items()},
                            posterior=list(map(str,post))))
        strict,bayes=first,second
    return history


def assess(items):
    compare=Counter()
    effects=Counter()
    edges=Counter()
    check(all(len(z[0])==3 for z in items))
    for decisions,record in items:
        for j,(row,movement) in enumerate(zip(decisions,record["moves"],strict=True)):
            baseline=movement[0][0]
            orig=movement[1][0]
            strict,bayes=row["next"]
            values=record["totals"][j+1][-5:]
            check(values[orig]==record["totals"][j+1][0])
            compare.update(dict(strict=values[strict],bayes=values[bayes],registered=values[orig],
                                frozen16=values[2],constant64=values[3],hold_step=values[baseline]))
            for name,idx in (("strict",0),("bayes",1)):
                current=row["old"][idx]
                action=row["next"][idx]
                delta=values[current]-values[action]
                effects.update({name+"_gain":delta,name+"_update":int(action!=current),
                                name+"_good":int(delta>0),name+"_bad":int(delta<0)})
            for lo,hi in row["intervals"].values():
                edges.update(dict(wins=int(F(hi)<0),loses=int(F(lo)>0),
                                  uncertain=int(F(lo)<0<F(hi))))
    scale=294*len(items)*Q**2
    return dict(records=len(items),scores={k:str(F(v,scale)) for k,v in compare.items()},
                changes={k:str(F(v,scale)) if k.endswith("_gain") else v for k,v in effects.items()},
                intervals=dict(edges))


def run():
    rules={}
    for idx,cases in data():
        visible=[[(g,t[:3]) for g,t in batch] for batch in cases]
        rules[idx]=choose(visible)
    frozen=digest({str(k):v for k,v in rules.items()})
    scores=read("84_run")
    groups={}
    for family in ("new","reused"):
        group=[(rules[i],scores["records"][str(i)]) for i in CAL[family] if i in rules]
        groups[family]=assess(group)
    def simple(rule):
        return [[WEIGHTS[e] for e in v["next"]] for v in rule]
    return dict(frozen=frozen,limit=LIMIT,parts=groups,first=rules[16],
                paths={i:simple(rule) for i,rule in rules.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
