"""Extend the fixed student evidence for homogeneous simulated tasks using the same T alphabet."""
from fractions import Fraction as Q
from functools import cmp_to_key
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

from ..student_teacher_admit import fit as old

HERE=Path(__file__).parent
t,d,c,s,l,check=old.t,old.d,old.c,old.s,old.l,old.check
N,M,S,EPS=c.N,c.M,c.S,c.EPS
A=(16,17,18,19,20,21,22,24,26,28,30,32,36,40)
FILES=("PLAN.md","__init__.py","fit.py","test_fit.py","../student_teacher_admit/selection.json",
       "../student_teacher_admit/fit.py","../student_teacher_likelihood/grid.py",
       "../student_teacher_likelihood/dynamic.py","../student_teacher_watch/life.py")
FLOOR=t.GRID//100
WIDTH=571


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def order(h,one,i,z):
    check(len(h)==len(one)==len(i)==len(z) and min(one)>0)
    worse=[max(a,b) for a,b in zip(i,z,strict=True)]
    check(min(worse)>0)
    def compare(x,y):
        diff=one[y]*worse[x]-one[x]*worse[y]
        return (1 if diff>0 else -1) if diff else x-y
    ids=sorted(range(len(h)),key=cmp_to_key(compare))
    check(all(compare(x,y)<0 for x,y in zip(ids,ids[1:])))
    return ids


def prefix(ids,i,z,total,bits):
    target=total>>bits
    u=v=0
    for n,j in enumerate(ids):
        next_i,next_z=u+i[j],v+z[j]
        if max(next_i,next_z)>target:
            return n,u,v
        u,v=next_i,next_z
    return len(ids),u,v


def inputs(raw,packet):
    original=json.loads((old.HERE/"selection.json").read_bytes())
    check(original["files"]==old.identity() and original["packet"]==t.metadata(packet))
    check(original["threshold"]==WIDTH and original["budget"]==8 and original["grid"]==t.GRID)
    weights=t.previous.load(raw)
    k=t.g.lattice(128)[0]
    jumps=list(struct.unpack_from("<"+"h"*t.a.N,packet))
    policy=packet[2*t.a.N:]
    check(max(jumps)<=2*k and min(jumps)>=-2*k)
    check(len(policy)==(2*k+1)*(M+1) and policy[k]==d.ASK)
    return original,weights,k,jumps,policy


def movement(weights,k,steps):
    check(min(steps)>=-2*k and max(steps)<=2*k)
    out={}
    for key,dist in zip(s.a.KINDS,weights,strict=True):
        totals=[0]*(4*k+1)
        for j,mass in zip(steps,dist,strict=True):
            totals[2*k+j]+=mass
        out[key]=dict(totals=totals,row=d.rates(totals,t.a.TOTAL))
    return out


def assess(weights,k,steps,policy,confirm=False):
    durations={}
    measures={}
    evidence={}
    for name,entry in movement(weights,k,steps).items():
        row=entry["row"]
        traces=d.trace(policy,k,[row]*M)
        points=l.backward(row,WIDTH,N-1)
        if confirm:
            independent=l.forward(row,WIDTH,N-1)
            check(all(max(a[0],b[0])<=min(a[1],b[1]) for a,b in zip(points,independent,strict=True)))
        tail=l.survival(points,EPS)
        durations[name]=l.total(tail,N-1)
        measures[name]=l.exposure(traces,tail,N,1,EPS)
        evidence[name]=dict(rounded_mass=S-sum(row),trace_gap=traces[-1],last_error=points[-1][1]-points[-1][0])
    risk=max(measures[key]["declare"][1] for key in c.CONDITIONS)
    limit=max(durations[key][1] for key in c.CONDITIONS)
    return dict(laws={key:t.encode(values) for key,values in measures.items()},resource=c.span(c.lower_j(measures)),
                risk=t.hi(risk),conditional=t.hi(limit),durations=t.encode(durations),rounding=evidence)


def eligible(current,baseline):
    return dict(risk=20*current["risk"]<=t.GRID,limit=current["conditional"]<=8*t.GRID,
                hidden=current["laws"]["hidden"]["active"][0]>=baseline["laws"]["hidden"]["active"][0]-FLOOR,
                value=current["resource"][0]>=baseline["resource"][0]-FLOOR,
                advance=current["laws"]["one"]["active"][0]>baseline["laws"]["one"]["active"][1])


def best(choices):
    feasible=[item for item in choices if all(item["passed"].values())]
    if not feasible:
        return None
    return max(feasible,key=lambda row:(row["score"]["laws"]["one"]["active"][0],
                                        row["score"]["resource"][0],-row["modified"],row["power"]))


def replace(jumps,ids,count,k):
    check(0<=count<=len(ids))
    steps=jumps.copy()
    for j in ids[:count]:
        steps[j]=2*k
    return steps


def pack(steps):
    return struct.pack("<"+"h"*len(steps),*steps)


def run(raw,packet):
    files=identity()
    mark=t.start()
    original,weights,k,jumps,policy=inputs(raw,packet)
    baseline=original["score"]
    ids=order(*weights)
    clocks=dict(inputs=t.elapsed(mark),trials={})
    begin=t.start()
    validated=assess(weights,k,jumps,policy)
    for name,row in baseline["laws"].items():
        for metric,(left,right) in row.items():
            lo,hi=validated["laws"][name][metric]
            check(left<=lo<=hi<=right)
    clocks["baseline"]=t.elapsed(begin)
    choices=[]
    cache={}
    for power in A:
        start=t.start()
        count,qi,qs=prefix(ids,*weights[2:],t.a.TOTAL,power)
        steps=replace(jumps,ids,count,k)
        payload=pack(steps)
        if payload not in cache:
            cache[payload]=assess(weights,k,steps,policy)
        report=cache[payload]
        flags=eligible(report,baseline)
        choices.append(dict(power=power,count=count,passed=flags,score=report,
                            modified=sum(j!=v for j,v in zip(jumps,steps,strict=True)),
                            prefix_i=str(Q(qi,t.a.TOTAL)),prefix_s=str(Q(qs,t.a.TOTAL)),
                            packet=t.metadata(payload+policy)))
        print(power,count,report["laws"]["one"]["active"][0],flags,file=sys.stderr,flush=True)
        clocks["trials"][str(power)]=t.elapsed(start)
    picked=best(choices)
    begin=t.start()
    selected=replace(jumps,ids,picked["count"] if picked else 0,k)
    certified=assess(weights,k,selected,policy,confirm=True)
    check(certified==(picked["score"] if picked else validated))
    output=pack(selected)+policy
    check(output[2*t.a.N:]==packet[2*t.a.N:] and files==identity())
    clocks["check"]=t.elapsed(begin)
    clocks["total"]=t.elapsed(mark)
    return dict(files=files,grid=t.GRID,candidates=choices,unique=len(cache),control=validated,
                selected=picked["power"] if picked else None,packet=t.metadata(output),checked=certified,
                order=sha256(pack(ids)).hexdigest(),start_fresh=picked is not None),clocks,output


if __name__=="__main__":
    received,duration,packet=run(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out,Path(sys.argv[4]).open("xb") as target:
        print(json.dumps(duration,indent=2,sort_keys=True),file=out)
        target.write(packet)
    print(json.dumps(received,indent=2,sort_keys=True))
