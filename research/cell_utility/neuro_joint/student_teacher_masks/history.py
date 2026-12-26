"""Conditional re-entry probabilities by observed action history. No suffix or task label enters a mask."""
from functools import lru_cache
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_renewal import report as prior

m,r,t,check,G=prior.m,prior.r,prior.t,prior.check,prior.G
a,mul=m.a,m.f.product
HERE=Path(__file__).parent
CUTS=(8,16,24,32)
NAMES=("stop_early","stop_late","failed_once","failed_twice","exit8","exit16","exit24","exit32")
FILES=("PLAN.md","__init__.py","history.py","test_history.py",
       "../student_teacher_continuation/selection.json","../student_teacher_continuation/audit.json",
       "../student_teacher_renewal/moments.py","../student_teacher_renewal/results.json",
       "../student_teacher_renewal/report.py","../student_teacher_recovery/model.py",
       "../student_teacher_ambiguous/verify.py","../student_teacher_likelihood/dynamic.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def diff(x,y):
    check(0<=y[0]<=y[1] and 0<=x[0]<=x[1] and x[1]>=y[0])
    return [max(0,x[0]-y[1]),x[1]-y[0]]


def classes(stopped,verified,second,approved,confirmed,retired):
    # confirmed is a subset of second. approved passed at the first verification.
    basic=[stopped,diff(r.complement(verified),stopped),diff(diff(verified,second),approved),
           diff(second,confirmed)]
    check(len(retired)==len(CUTS))
    result=basic+[diff(v,u) for u,v in zip([m.ZERO]+retired[:-1],retired,strict=True)]
    check(len(result)==8 and all(0<=x<=y<=G for x,y in result))
    return result


def final_use(openings,deadline,chance):
    # If the verifier used p slots, the last realized cooperation is p+1+T.
    total=m.ZERO
    for p,weight in enumerate(openings[2:],2):
        n=deadline-p-1
        if n>0:
            total=a.add(total,mul(weight,r.complement(chance(p,n))))
    return total


def key(pilot,verified,extra,last):
    """Map an eligible observed prefix to a zero-based permit bit."""
    check(1<=pilot<=7 and (not extra or verified))
    if last:
        check(verified and pilot+3+int(extra)<=last<=32)
        return 4+(last-1)//8
    if verified:
        return 2+int(extra)
    return int(pilot>3)


class History:
    def __init__(self,holder,table):
        self.holder=holder
        self.bound=table["life"]["cap"]
        self.rules=tuple(map(tuple,table["first"]))
        check(table["mode"]==r.RETIRED and self.bound==471 and len(self.rules)==7)

    @lru_cache(None)
    def pilot(self,begin):
        validate=self.holder
        # Only use first three rows. Later extension of the law has no effect on this event.
        check(len(begin)==3 and validate.table[a.K]==1)
        rows=[validate.rows[x] for x in begin]
        _,no,lost=m.d.trace(validate.table,a.K,rows+[rows[-1]]*13)
        check(no[0]==0)
        n=sum(no[:4])
        return m.f.span((max(0,Q(n,m.S)-3*m.E),min(1,Q(n+lost,m.S)+3*m.E)))

    @lru_cache(None)
    def trial(self,seq):
        length=len(self.rules)
        hits,_=self.holder.trace(seq[:length])
        pieces=[self.holder.pair(seq[i],seq[i+1],rule) for i,rule in enumerate(self.rules,1)]
        direct=[mul(first,x[0]) for first,x in zip(hits,pieces,strict=True)]
        confirmed=[mul(first,x[2]) for first,x in zip(hits,pieces,strict=True)]
        opening=self.holder.admission(seq,self.rules)
        early,late=a.add(*direct),a.add(*confirmed)
        m.audit.fits(a.add(early,late),opening["opening"])
        return self.pilot(seq[:3]),early,late,opening

    def measure(self,old,new,b):
        check(0<=b<=32)
        seq=tuple(old if i<b else new for i in range(9))
        no,yes,late,first=self.trial(seq)
        def chance(p,n):
            return self.holder.probability(old,new,self.bound,n,min(n,max(0,b-p)))
        retired=[final_use(first["times"],h,chance) for h in CUTS]
        data=classes(no,first["verify"],first["extra"],yes,late,retired)
        m.audit.fits(a.add(*data[:4]),r.complement(first["opening"]))
        return data


def run(raw,packet):
    stamp=t.start()
    files=identity()
    item=prior.picks()["exact"]
    jobs=prior.b.read("renewal","results")
    check(jobs["files"]==prior.identity() and tuple(jobs["columns"])==prior.COLUMNS)
    selected=jobs["methods"]["exact"]
    check(selected["key"]==item["key"] and selected["cap"]==471 and selected["bytes"]==24)
    table,totals,moves,rows=m.audit.read(raw,packet)
    holder=m.Changes(table,totals,rows)
    calc=History(holder,item)
    clock=dict(prepare=t.elapsed(stamp),paths={})
    tables={}
    overlap=0
    for name,record in selected["records"].items():
        start=t.start()
        old,new=[m.KINDS.index(x) for x in name.split("_to_")]
        measurements=[]
        for cut,entry in enumerate(record["rows"]):
            check(cut==entry[0])
            if cut<=32:
                measurements.append(calc.measure(old,new,cut))
            overlap=max(overlap,m.audit.fits(a.add(*measurements[-1]),entry[1]))
        check(len(measurements)==33)
        tables[name]=measurements
        clock["paths"][name]=t.elapsed(start)
        print(name,overlap,file=sys.stderr,flush=True)
    for source in m.KINDS:
        starts=[]
        for name,record in tables.items():
            first,last=name.split("_to_")
            if first==source:
                starts.append(record[32])
            elif last==source:
                starts.append(record[0])
        check(len(starts)==4)
        for band in zip(*starts,strict=True):
            check(max(v[0] for v in band)<=min(v[1] for v in band))
    check(files==identity())
    clock["total"]=t.elapsed(stamp)
    return dict(files=files,names=NAMES,grid=G,paths=tables,endpoint_gap=overlap),clock


if __name__=="__main__":
    result,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
