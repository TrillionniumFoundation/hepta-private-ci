"""Exact two-observation branch probabilities under varying conditional replacement."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import bounds as b
from ..student_teacher_ambiguous import verify as audit
from ..student_teacher_margin import solve as margin

a,check,HERE,G=audit.a,audit.check,b.HERE,b.G
K,R,W,E,D,T=a.K,a.R,a.W,a.E,a.D,a.T
FILES=("PLAN.md","stress.py","test_stress.py","bounds.py","../student_teacher_ambiguous/selection.json",
       "../student_teacher_ambiguous/independent.py","../student_teacher_ambiguous/audit.json",
       "../student_teacher_margin/solve.py","../student_teacher_adaptive/risk.cc",
       "../student_teacher_recheck/lifetime.cc")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def polynomial(action,totals,tails):
    mode,s,left,right=action
    if mode==a.ONCE:
        y=max(tail[a.index(s)] for tail in tails[2:])
        return [((y*T,0),(y*T,0)),(T,0),1]
    check(mode in (a.WINDOW,a.TWICE))
    if mode==a.TWICE:
        left,right=-R,R+1
    ordinary=[]
    for i in (2,3):
        slope=0
        intercept=tails[i][a.index(right)]*T
        for j in range(left,right):
            best=max(tail[a.index(s-j)] for tail in tails[2:])
            intercept+=totals[i][j+R]*best
            slope+=totals[i][j+R]*(T*int(s-j<=R)-best)
        ordinary.append((intercept,slope))
    at_high=T if right<=R else max(tail[a.index(s-R)] for tail in tails[2:])
    return [ordinary,(at_high,T-at_high),2]


def branch(coefficients,q):
    normal,peak,steps=coefficients
    if steps==1:
        return a.r.adverse([a.wrap(Q(normal[0][0],T*T),E)]*4,q)
    top=peak[0]*D+peak[1]*q
    base=max(x*D+y*q for x,y in normal)
    check(base<=T*top)
    return a.wrap(Q((D-q)*base+q*top*T,T*T*D*D),E*steps)


def repeated(policy,moves,row,rule,cap):
    accepted=0
    used=0
    actual=0
    trial=0
    for j in moves:
        x=0
        opened=False
        n=0
        for mode,s,low,high in rule:
            n+=1
            x+=j
            decision=2 if x>K else 0 if x< -K else policy[n*W+K+x]
            if decision==0:
                break
            if decision==1:
                continue
            n+=1
            if mode==a.ONCE:
                opened=j>=s
            elif mode==a.TWICE or low<=j<high:
                n+=1
                opened=(2*j>=s)
            else:
                opened=j>=high
            break
        check(n<=16)
        trial+=row[j+R]*n
        if opened:
            accepted+=row[j+R]
            used+=row[j+R]*(64-n)
            actual+=row[j+R]*(64-n if j>=0 else min(64-n,(cap-j-1)//(-j)))
    def bounded(value,cap):
        return a.r.span((max(0,Q(value,T)-cap*E),min(cap,Q(value,T)+cap*E)))
    return dict(opened=bounded(accepted,1),trials=bounded(trial,16),potential=bounded(used,64),active=bounded(actual,64))


def run(raw,packet):
    files=identity()
    selected=b.read("ambiguous","selection")
    check(selected["main"]==11*10**7)
    case=selected["levels"][str(selected["main"])]
    cap=case["cap"]
    rule=case["tiers"]["adaptive"]["pick"]["rule"]
    table,totals,moves,rows=audit.read(raw,packet)
    check(all({i-R for i,w in enumerate(row) if w}==moves for row in totals))
    tails=a.read(totals)
    coefficients=[polynomial(action,totals,tails) for action in rule]
    for q in (0,selected["main"],D):
        for gate,model in zip(rule,coefficients,strict=True):
            expected,_=a.full_precision(totals,tails,gate,q)
            observed=branch(model,q)
            check(max(abs(x-y) for x,y in zip(expected,observed,strict=True))<=1)
    packed=dict(rows=[margin.a.k.pack(row) for row in rows[2:]],error=max(a.S-sum(row) for row in rows[2:]))
    with margin.a.compiled() as (fn,model),margin.f.a.compiled() as (clock,life):
        def risk(q):
            gates=[branch(record,q) for record in coefficients]
            outcome,_=margin.a.solve(fn,table,packed,moves,gates,q)
            return outcome["interval"]
        opening=margin.bracket(risk,G//20)
        check(opening["pass_at"]>=selected["main"])
        durations={}
        for n in (62,63):
            result=margin.bracket(lambda q:a.r.span(margin.f.a.lifetime(clock,packed,q,cap,n)),8*G)
            combo=margin.joint(opening,result)
            durations[n]=dict(bound=result,combined=combo)
    check(files==identity())
    replicas={name:repeated(table,moves,weight,rule,cap) for name,weight in zip(
        ("hidden","one","independent","sizes"),totals,strict=True)}
    return dict(grid=G,denominator=D,level=selected["main"],files=files,opening=opening,life=durations,
                repeated=replicas,compiler=model,duration_binary=life)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),sort_keys=True,indent=2))
