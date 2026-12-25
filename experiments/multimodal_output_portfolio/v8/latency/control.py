"""Millisecond-independent integer timing rules. No model or targets required."""
import math
from statistics import median

STAGES=('early','middle','late')
FRACTIONS=(0,.25,.5,.75,1.,1.25)
GAMMA=1.5
EXPIRY=2.


def finishes(group):
    seen=0
    done=[]
    for stage in group['stages']:
        seen+=stage['compute_ns']
        done.append(seen+stage['exit_ns'])
    return done


def calibrate(groups):
    total=list(zip(*(finishes(g) for g in groups),strict=True))
    costs=[[g['stages'][j]['compute_ns']+g['stages'][j]['exit_ns'] for g in groups] for j in (1,2)]
    first,last=map(median,(total[0],total[2]))
    assert last>first
    cap=[round(first+p*(last-first)) for p in FRACTIONS]
    return dict(deadlines_ns=cap,median=[round(median(c)) for c in costs],worst=[max(c) for c in costs])


def proceed(plan,clock,budget,index):
    if plan is None:
        return True
    return clock+plan[index]<=budget


def causal(group,plan,budget):
    elapsed=0
    for j in (0,1):
        elapsed+=group['stages'][j]['compute_ns']
        if not proceed(plan,elapsed,budget,j):
            return j
    return 2


def aggregate(entries,budget):
    # (stage, completion time, expected moment, sampled moment, sampled matches)
    n=len(entries)
    valid=[t<=budget for j,t,*scores in entries]
    def risk(k):
        v=[e[k] if ok else math.exp(GAMMA*EXPIRY) for e,ok in zip(entries,valid,strict=True)]
        return round(math.log(sum(v)/n)/GAMMA,8)
    return dict(exit_counts=[sum(row[0]==j for row in entries) for j in range(3)],
        groups=n,misses=n-sum(valid),mean_ms=round(sum(row[1] for row in entries)/n/1e6,4),
        expected=risk(2),sampled=risk(3),
        on_time_correct=sum(e[4] for e,ok in zip(entries,valid,strict=True) if ok))


def entry(group,j):
    stage=group['stages'][j]
    return j,finishes(group)[j],stage['moment'],stage['sampled_moment'],stage['correct']


def replay(groups,plans):
    results=[]
    for budget in plans['deadlines_ns']:
        choices={name:[entry(g,j) for g in groups] for j,name in enumerate(STAGES)}
        for p in ('median','worst'):
            choices[p]=[entry(g,causal(g,plans[p],budget)) for g in groups]
        def hindsight(g):
            loss=lambda e:e[2] if e[1]<=budget else math.exp(GAMMA*EXPIRY)
            return min((entry(g,j) for j in range(3)),key=loss)
        choices['oracle']=[hindsight(g) for g in groups]
        results.append({k:aggregate(v,budget) for k,v in choices.items()})
    return results
