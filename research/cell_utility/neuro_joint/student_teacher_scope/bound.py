"""A family of optimistic utility bounds restricted to information available before a restart."""
from bisect import bisect_right
from fractions import Fraction as Q
from hashlib import sha256
from math import lcm
from pathlib import Path
import json
import sys

from . import observe as obs
from ..student_teacher_masks import envelope as old

m,check,t,HERE,S,G=obs.m,obs.check,obs.t,obs.HERE,obs.S,obs.G
H,O,I,Z=m.KINDS
U=lcm(S,G,m.E.denominator)
PAY=old.PREC
W=U*PAY
FEES=("least","threshold","vector")
FILES=("PLAN.md","observe.py","test_observe.py","observations.json","bound.py","test_bound.py",
       "../student_teacher_masks/history.json","../student_teacher_masks/envelope.py",
       "../student_teacher_masks/prior.json","../student_teacher_masks/prior_audit.json",
       "../student_teacher_reserve/selection.json","../student_teacher_reserve/verified.json",
       "../student_teacher_reserve/mass.json","../student_teacher_pilot/price.json")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


class Positive:
    """Supremum over arbitrary [0,1] continuation weights at each observable state."""
    def __init__(self,a,b,e0,e1):
        check(len(a)==len(b) and min(a)>=0 and min(b)>=0 and min(e0,e1)>=0)
        # For a probability p, a*p-b*(1-p)>0 exactly above b/(a+b).
        cuts={}
        for good,bad in zip(a,b,strict=True):
            if good+bad:
                x=Q(bad,good+bad)
                cuts[x]=cuts.get(x,0)+good+bad
        self.edges=sorted(cuts)
        self.lines=[(e0,e1-e0)]
        for x in self.edges:
            value,slope=self.lines[-1]
            up=cuts[x]
            check(up%x.denominator==0)
            self.lines.append((value-(up//x.denominator)*x.numerator,slope+up))
        self.pos=a
        self.neg=b
        self.error=e0,e1

    def at(self,p):
        index=bisect_right(self.edges,p)
        c,m=self.lines[index]
        return c+p*m

    def brute(self,p):
        k,n=p.numerator,p.denominator
        check(0<=k<=n)
        e0,e1=self.error
        gain=sum(max(0,k*a-(n-k)*b) for a,b in zip(self.pos,self.neg,strict=True))
        return Q(gain+(n-k)*e0+k*e1,n)

    def root(self,limit,fee):
        # Strictly positive requires p>limit from identical-prefix scenarios.
        # A convex curve starting below fee has at most one upward crossing.
        if limit is None:
            return None
        if self.at(limit)>fee:
            return limit
        if self.at(Q(1))<=fee:
            return None
        low=bisect_right(self.edges,limit)
        high=len(self.edges)
        while low<high:
            mid=(low+high)//2
            if self.at(self.edges[mid])>fee:
                high=mid
            else:
                low=mid+1
        y,slope=self.lines[low]
        check(slope>0)
        x=Q(fee-y,slope)
        check(limit<=x<1 and self.at(x)==self.brute(x)==fee)
        return x


def cash(price,length):
    return price.deployment(255)*W+(length-24)*price.wire*W/price.periods


def domains(observed,kind,pay,loss):
    good,miss,cells=observed[Z]
    bad,_,flags=observed[H]
    a=[pay*v*(U//S) for v in good[kind]]
    b=[loss*v*(U//S) for v in bad[kind]]
    # For the negatively priced history class we need only a lower bound on mass.
    a.extend(pay*hi*(U//G) for _,hi in cells)
    b.extend(loss*lo*(U//G) for lo,_ in flags)
    check(len(a)==len(b)==obs.SIZES[kind])
    delta=7*m.E*U
    check(delta.denominator==1)
    return Positive(a,b,loss*int(delta),pay*(int(delta)+miss*(U//S)))


def individual(cases,price,law):
    def search(source,target,n):
        case,=[item for item in cases if (item.first,item.second,item.cut)==(source,target,n)]
        _,v=price.flow(law[source],law[target],case.fields)
        return case,v
    first,credit=search(Z,H,32)
    second,penalty=search(H,Z,37)
    check(penalty<=0)
    # Clipping favorable credit at zero relaxes the comparison when it too is negative.
    credit=max(0,credit)
    curves=[]
    for i in range(256):
        fixed=price.deployment(i)*W
        a=credit*first.mass[i][1]*(U//G)
        b=-penalty*second.mass[i][0]*(U//G)
        curves.append((-b-fixed,a+b))
    return credit,-penalty,curves


def direct_limit(previous):
    fixed=Q(previous["deduction"])
    limits=[]
    for b,m,_,_ in previous["pairs"]:
        if b+m<=fixed:
            return None
        limits.append(Q(fixed-b,m) if b<fixed else Q(0))
    return max(limits)


def masks_limit(lines,limit):
    if limit is None:
        return None
    if not any(a+b>0 for a,b in lines):
        return None
    return max(limit,min(Q(-a,b) for a,b in lines if a+b>0))


def value(item,rate):
    return item[0]+item[1]*rate


def display(raw):
    return old.ceil(raw/(64*U))


def present(x):
    return None if x is None else str(x)


def assess(kind,calc,price,masks,entry,candidate):
    widths=(24,26,24+(obs.SIZES[kind]+7)//8)
    charges=[cash(price,v) for v in widths]
    check(charges==sorted(charges))
    bound=direct_limit(entry)
    endpoints=[calc.root(bound,fee) for fee in charges]
    old_limit=masks_limit(masks,bound)
    first=[min((x for x in (v,old_limit) if x is not None),default=None) for v in endpoints[:2]]
    if candidate["first"] is not None:
        check(first[1] is not None and first[1]<=Q(candidate["first"][0]))
    # One convex upper function across all p. The old masks have independent costs.
    gaps=[None,None]
    maxima=[None,None]
    samples={}
    records={Q(p,100) for p in old.PROBES}
    winners=candidate["winning"]
    for label,policy in candidate["knots"]:
        x=Q(label)
        lower=value(winners[policy],x)*(U//G)
        base=max(value(row,x) for row in masks)
        optimistic=calc.at(x)
        for j in range(2):
            gap=max(base,optimistic-charges[j])-lower
            check(gap>=0)
            if gaps[j] is None or gap>gaps[j]:
                gaps[j]=gap
                maxima[j]=x
    for x in records|set(maxima):
        check(calc.at(x)==calc.brute(x))
        opportunity=calc.at(x)
        fixed=max(value(row,x) for row in masks)
        same=max(Q(0),min(value(row,x) for row in entry["pairs"])-Q(entry["deduction"]))*(U//G)
        single=[max(Q(0),opportunity-f) for f in charges]
        inclusive=[max(fixed,z) for z in single[:2]]
        check(fixed>=0)
        if x in records:
            observed=candidate["survey"][str(int(x*100))]["worst"]
            check(observed<=display(min(same,inclusive[1])))
            samples[int(x*100)]=dict(lower=observed,same=display(same),masks=display(fixed),
                                     alone=[display(z) for z in single],combined=[display(z) for z in inclusive])
    return dict(bytes=widths,fees=[str(c/W) for c in charges],
                states=len(calc.pos),edges=len(calc.edges),same=present(bound),
                necessary=[present(x) for x in endpoints],with_masks=[present(x) for x in first],
                actual=candidate["first"],sample=samples,gap=[display(v) for v in gaps],
                max_at=[str(x) for x in maxima])


def run(raw,packet,binary):
    stamp=t.start()
    files=identity()
    inputs,summary=obs.observations(raw,packet,binary)
    baseline=old.prior.b.read("scope","observations")
    check(summary==baseline["law"] and baseline["files"]==obs.identity())
    original=old.prior.b.read("masks","prior")
    selected=old.prior.b.read("reserve","selection")
    check(old.prior.b.read("reserve","verified")["source"]==files["../student_teacher_reserve/selection.json"])
    check(original["files"]==old.identity() and original["independent"] is None)
    cases=old.scenarios(old.prior.b.read("masks","history"))
    law,confidence,independent=old.sources("prior")
    check(independent is None and confidence==selected["confidence"])
    fees=old.prior.b.read("pilot","price")
    result={}
    clock=dict(prepare=t.elapsed(stamp),prices={})
    for key,(b,c,k) in old.PRICES.items():
        mark=t.start()
        rate=old.Price(Q(b,10**6),Q(c,100),k,Q(fees["tree"]),Q(fees["extra_choice"]))
        positive,negative,controls=individual(cases,rate,law)
        setting=original["results"][key]["cut32"]
        table=selected["results"][key]["cut32"]
        out={}
        for kind in (obs.Y,obs.TY):
            front=domains(inputs,kind,positive,negative)
            out[kind]=assess(kind,front,rate,controls,setting,table)
        result[key]=dict(states=out,favorable=positive,loss=negative)
        clock["prices"][key]=t.elapsed(mark)
    check(files==identity())
    clock["total"]=t.elapsed(stamp)
    return dict(files=files,confidence=confidence,grid=PAY,results=result),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
