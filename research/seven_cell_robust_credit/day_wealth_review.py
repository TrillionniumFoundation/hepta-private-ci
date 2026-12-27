"""Second reconstruction from pins, sorted calendar joins and rational arithmetic."""
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction
from itertools import product
from math import floor
from pathlib import Path
import sys

from delay_review import CASES, Kernel, NAME, check, combine, fingerprint, inspect
from delay_review import key, model, read, repeat, statistics, wire

U=65536
V=U**2
NAMES=("M_over_L","M_over_E","H_over_E","probability")
VISIBILITY=("immediate","lag7","full")
DIGEST="d7b58d91f5e9b5912b5bc86667c069d68c44c151ab9931a13c034a8658d999a1"


def join():
    a,b=[read("day_wealth_"+str(i)+".json") for i in (1,2)]
    left=a.pop("cases")
    right=b.pop("cases")
    check(a==b and len(left)==len(right)==16 and max(left)<min(right))
    report=dict(cases={**left,**right},**a)
    check(fingerprint(report)==DIGEST)
    return report


def factors(records,idx):
    state=[U]*3
    peak=3*U
    cross=None
    proof=[]
    for day,limit,diff in records:
        value=Fraction(diff[idx],limit) if limit else Fraction(0)
        z=floor((1+value)*V)
        before=state
        state=[min(U*4096,floor(old*(1+Fraction(k,4)*(Fraction(z,V)-1))))
               for k,old in enumerate(before,1)]
        check(all(0<=w<=U*4096 for w in state))
        peak=max(peak,sum(state))
        if not cross and peak>=3*2560*U:
            cross=day
        proof.append([day,z,*state])
    return dict(peak=peak,first=cross,final=sum(state),digest=fingerprint(proof))


def review(days,prior,actions,compare,report):
    # The long table and every recent count are recovered without a rolling sum.
    train=model(prior)
    prior_rate=[int(Fraction(1+sum(abs(y-x)>20 for x,y in train[j]),2+len(train[j]))*U)
                for j in range(48)]
    clock={(date.fromisoformat(t),g):x for t,values in days for h,g,x,_ in values}
    week=timedelta(days=7)
    history={}
    timetable=[]
    squares=[0,0]
    counts=Counter()
    for t,values in days:
        d=date.fromisoformat(t)
        counts["days"]+=1
        history[t]={}
        outcomes=[]
        for h,g,x,y in values:
            check(x==clock[d,g])
            event=int(abs(y-x)>20)
            seen=h in actions[t]
            if compare is None:
                samples=[clock[s,g]-clock[s-week,g] for j in range(28)
                         if (s:=d-timedelta(days=j),g) in clock and (s-week,g) in clock]
                hits=sum(abs(e)>20 for e in samples)
                p=prior_rate[g]
                q=int((Fraction(p,U)*16+hits)*U/(16+len(samples)))
                history[t][h]=[p,q]
                changes=[(p-q)*(p+q-2*result*U) for result in range(2)]
                for j,prob in enumerate([p,q]):
                    squares[j]+=(event*U-prob)**2
            else:
                changes=[int((h in compare[t])==result)-int(seen==result) for result in range(2)]
            if not any(changes):
                continue
            counts["active"]+=1
            if seen:
                stage=0
            elif (d+week,g) in clock:
                check(y==clock[d+week,g])
                stage=1
            else:
                stage=2
            counts[("direct","lagged","missing")[stage]]+=1
            outcomes.append((stage,event,changes))
        bound=sum(max(map(abs,z)) for _,_,z in outcomes)
        counts["informative"]+=int(bool(bound))
        row=[]
        for level in range(3):
            terms=[loss if stage>level else [loss[event]] for stage,event,loss in outcomes]
            lo=sum(min(t) for t in terms)
            if len(terms)<=8 and sum(len(t)==2 for t in terms)<=5:
                check(lo==min(map(sum,product(*terms))))
            row.append(lo)
        timetable.append([t,bound,row])
    check(report["rows"]==fingerprint(timetable))
    check(report["totals"]==[sum(row[2][j] for row in timetable) for j in range(3)])
    for k in ("active","direct","lagged","missing","days","informative"):
        check(report[k]==counts[k])
    if compare is None:
        check(report["squares"]==squares)
        check(report["predictions"]==fingerprint(history))
    for i,desc in enumerate(VISIBILITY):
        check(report[desc]==factors(timetable,i))
    if report["full"]["first"]:
        first=date.fromisoformat(report["full"]["first"])
        check(report["lag7"]["first"] is None or first<=date.fromisoformat(report["lag7"]["first"]))
        return dict(full=str(first),week_later=str(first+week),last=days[-1][0],
                    lag7=report["lag7"]["first"],
                    unknown_on_first=sum(1 for t,_,row in timetable if t<=str(first) and row[1]<row[2]))
    return None


def compute(center,ab,c):
    before=combine("lock")
    after=combine("score")
    report=join()
    check(fingerprint(before)==report["parent"]==after["lock"])
    check(report["threshold"]==2560 and report["denominator"]==3*U)
    native=Kernel(center)
    pins=read("delay_ab.json")|read("delay_c.json")
    crossings={}
    totals=Counter()
    for site,year in CASES:
        n=key(site,year,"")
        plan=before["cases"][n]
        truth=after["cases"][n]
        check(truth["available"]==(n in report["cases"]))
        if not truth["available"]:
            continue
        item=report["cases"][n]
        a,b=[inspect(ab/(n+p+".csv"),year,p,pins[n+p],plan[p.lower()]) for p in "AB"]
        batch=inspect(c/(n+"C.csv"),year,"C",pins[n+"C"],truth["c"])
        table=model(a+b)
        picks,_=repeat(native,[statistics(table[j]) for j in range(48)],batch)
        actions={NAME[tag]:v for tag,v in picks.items()}
        parent=plan["search"]["M"]["result"]["E"]
        alt=plan["search"]["M"]["result"]["H"]
        choices=[("auto","auto.28.16"),(parent,"auto.28.16"),(parent,alt),("auto",None)]
        for name,(first,last) in zip(NAMES,choices,strict=True):
            r=item["panel"][name]
            left,cost,hits=actions[first]
            if last:
                right,fees,good=actions[last]
                check(sum(cost)-sum(fees)==r["loss_gain"] and good-hits==r["totals"][2])
            event=review(batch,a+b,left,actions[last][0] if last else None,r)
            if event:
                crossings[n+"_"+name]=event
            totals["comparisons"]+=1
        check(item["fees"]==sum(20*(len(values)//4) for _,values in batch))
        check(item["labels"]==sum(len(values) for _,values in batch))
        totals["days"]+=len(batch)
        totals["labels"]+=item["labels"]
    check(native.calls==report["daycenter"]==after["calls"])
    check(report["evidence"]==report["tests"]["valid_calls"]+totals["days"]*36)
    return dict(complete=DIGEST,crossings=crossings,totals=totals,center=native.calls)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(compute(*map(Path,sys.argv[1:]))))
