"""Reduce repeated history laws, then form an exact linear envelope over 34,512 choices."""
from bisect import bisect_left
from fractions import Fraction as Q
from itertools import groupby
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from . import generate as g
from ..student_teacher_reserve import fit as anchor

HERE,t,check,G=g.HERE,g.t,g.check,g.G
old,S=anchor.old,anchor.S
N=g.COUNT+256
BASE=g.A+256
FILES=("PLAN.md","generate.py","mass.json","time.cc","direct.py","audit.json","solve.py","test_solve.py",
       "../student_teacher_masks/history.json","../student_teacher_masks/prior.json",
       "../student_teacher_reserve/fit.py","../student_teacher_reserve/selection.json",
       "../student_teacher_scope/results.json","../student_teacher_invariance/transfer.json",
       "../student_teacher_pilot/price.json","../student_teacher_renewal/results.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def at(line,x):
    return line[0]*x.denominator+line[1]*x.numerator


def label(index):
    if index<BASE:
        return anchor.name(index)
    theta,s=g.params(index-256)
    return f"T{theta}@{s}"


def envelope(lines):
    # Keep zero-length contacts until the last pass, for isolated tie winners.
    queue=[]
    for j in sorted(range(len(lines)),key=lambda i:(lines[i][1],-lines[i][0],i)):
        a,b=lines[j][:2]
        if queue and b==lines[queue[-1][0]][1]:
            continue
        while queue:
            i,end=queue[-1]
            c,d=lines[i][:2]
            cross=Q(c-a,b-d)
            if end is None or cross>=end:
                break
            queue.pop()
        queue.append((j,cross if queue else None))
    chosen=queue[0][0]
    segments=[]
    knots=[(Q(0),old.best(lines,Q(0)))]
    for x,row in groupby(queue[1:],key=lambda z:z[1]):
        members=[i for i,_ in row]
        if x>=1:
            break
        if x>0:
            segments.append(chosen)
            knots.append((x,min(chosen,*members)))
        chosen=members[-1]
    segments.append(chosen)
    knots.append((Q(1),old.best(lines,Q(1))))
    check(len(segments)==len(knots)-1)
    return knots,segments


def verify(lines,knots,segments):
    # Gap between the envelope and any other line is convex. Its minimum is at
    # a crossing bracketing that line's slope, possibly on a flat interval.
    slopes=[lines[j][1] for j in segments]
    check(all(a<b for a,b in zip(slopes,slopes[1:])))
    for j,(x,i) in enumerate(knots):
        check(j==0 or x>knots[j-1][0])
        for k in segments[max(j-1,0):j+1]:
            check(at(lines[i],x)==at(lines[k],x))
    for i,row in enumerate(lines):
        k=bisect_left(slopes,row[1])
        indices=(k,k+1) if k<len(slopes) and slopes[k]==row[1] else (k,)
        for j in indices:
            x,leader=knots[j]
            difference=at(lines[leader],x)-at(row,x)
            check(difference>0 or difference==0 and leader<=i)
        if len(indices)==2:
            check(row[:2]!=lines[segments[k]][:2] or segments[k]<=i)


def groups(cases,flows,streams):
    by_source={}
    for i,(case,(v,_)) in enumerate(zip(cases,flows,strict=True)):
        key=tuple(g.old.RULES.index(case.first if j<case.cut else case.second) for j in range(7))
        bucket=(case.good(False),streams.index(list(key)))
        by_source.setdefault(bucket,[]).append((v,i))
    return by_source


def reduce(candidates,raw):
    low,j=min(candidates)
    earliest=min(k for _,k in candidates)
    for a,b in struct.iter_unpack("<QQ",raw):
        # Within this bucket each threshold has a common probability interval.
        # x * P.low for x>=0, x * P.high otherwise. Resolve any zero plateau
        # by choosing the earliest scenario, as before dimensional reduction.
        value=low*(b if low<0 else a)
        idx=earliest if not b or not a and low>=0 else j
        yield value,idx


def extend(raw,buckets,initial,fee):
    width=16*g.COUNT
    check(len(raw)==52*width)
    top={True:None,False:None}
    for (favored,lookup),entries in buckets.items():
        data=memoryview(raw)[width*lookup:width*(lookup+1)]
        choices=reduce(entries,data)
        previous=top[favored]
        if previous is None:
            top[favored]=list(choices)
        else:
            top[favored]=[min(x,y) for x,y in zip(previous,choices,strict=True)]
    result=initial.copy()
    for (u,i),(v,j) in zip(top[True],top[False],strict=True):
        result.append((min(u,v)-fee,max(0,u-v),i,j))
    check(len(result)==N)
    return result


def report(lines,record,offer):
    check(anchor.digest(lines[:BASE])==record["lines"])
    knots,segments=envelope(lines)
    verify(lines,knots,segments)
    old_knots,old_segments=envelope(lines[:BASE])
    check([label(i) for i in old_segments]==record["segments"])
    check([[str(x),label(j)] for x,j in old_knots]==record["knots"])
    chosen={*segments,*[j for _,j in knots]}
    policy={label(j):lines[j] for j in chosen}
    survey={}
    for percent in old.PROBES:
        p=Q(percent,100)
        leader=old.best(lines,p)
        prior=old.best(lines[:BASE],p)
        value=old.lower_price(old.evaluate(lines[leader],p))
        previous=old.lower_price(old.evaluate(lines[prior],p))
        check(previous==record["survey"][str(percent)]["worst"]<=value)
        entry=offer["sample"][str(percent)]
        check(value<=min(entry["same"],entry["combined"][1]))
        survey[percent]=dict(label=label(leader),lower=value,existing=previous,
                             upper=entry["combined"][1],shared=entry["same"])
    crossing=None
    for i,(a,b,_,_) in enumerate(lines):
        if a+b>0:
            check(a<=0)
            point=(Q(-a,b),i)
            crossing=min(point,crossing) if crossing else point
    if crossing is not None:
        check(offer["with_masks"][1] is not None and Q(offer["with_masks"][1])<=crossing[0])
        if record["first"] is not None:
            check(crossing[0]<=Q(record["first"][0]))
    else:
        check(record["first"] is None)
    return dict(lines=anchor.digest(lines),survey=survey,knots=[[str(x),label(j)] for x,j in knots],
                winning=policy,segments=[label(j) for j in segments],
                necessary=offer["with_masks"][1],baseline=record["first"],
                first=None if crossing is None else [str(crossing[0]),label(crossing[1])])


def run(path):
    start=t.start()
    files=identity()
    read=old.prior.b.read
    data=path.read_bytes()
    meta=read("slope","mass")
    g.validate(data,meta)
    check(read("slope","audit")["source"]==files["mass.json"])
    old_result=read("reserve","selection")
    upper=read("scope","results")
    check(upper["files"]["../student_teacher_reserve/selection.json"]==files["../student_teacher_reserve/selection.json"])
    cases=old.scenarios(read("masks","history"))
    law,confidence,fresh=old.sources("prior")
    check(fresh is None and confidence==old_result["confidence"]==upper["confidence"])
    flags=[case.good(False) for case in cases]
    fees=read("pilot","price")
    clock=dict(prepare=t.elapsed(start),prices={})
    result={}
    for key,(b,c,k) in old.PRICES.items():
        before=t.start()
        price=old.Price(Q(b,10**6),Q(c,100),k,Q(fees["tree"]),Q(fees["extra_choice"]))
        values,flows=old.payment(cases,law,price)
        initial=old.coefficients(values,flags)
        bundles=groups(cases,flows,meta["streams"])
        check(len(bundles)==54 and sum(tag for tag,_ in bundles)==2)
        fee=old.ceil((price.deployment(255)+2*price.wire/price.periods)*G*S)
        lines=extend(data,bundles,initial,fee)
        result[key]=report(lines,old_result["results"][key]["cut32"],upper["results"][key]["states"]["TY"])
        clock["prices"][key]=t.elapsed(before)
        print(key,clock["prices"][key],file=sys.stderr,flush=True)
    check(files==identity())
    clock["total"]=t.elapsed(start)
    return dict(files=files,confidence=confidence,summary_grid=S,coefficient_grid=64*G*S,
                candidates=N,represented=N*520*5,actual=g.COUNT*54*5+256*520*5,results=result),clock


if __name__=="__main__":
    answer,clock=run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(answer,sort_keys=True,separators=(",",":")))
