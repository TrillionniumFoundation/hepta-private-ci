"""Exact local prefixes and independent 47-peer histograms, using only public simulator laws."""
from hashlib import sha256
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from . import kernel as k
from ..student_teacher_alphabet import fit as fit
from ..student_teacher_renewal import report as report

check,scale,HERE,t=k.check,k.SCALE,k.HERE,report.t
NAMES=("independent","sizes")
keys=(512,2048,8192,16384)
peers=(512,2048,4096,8192)
BUDGETS=(*zip(keys,peers,strict=True),(k.W,19600))
FILES=("PLAN.md","__init__.py","kernel.py","coefficients.cc","test_kernel.py",
       "marginals.py","test_marginals.py","../student_teacher_renewal/results.json",
       "../student_teacher_exchange/projection.json","../student_teacher_exchange/generator.py",
       "../student_teacher_decide/law.py","../student_teacher_empirical/prior.py",
       "../student_teacher_alphabet/law.py","../student_teacher_tilt/constants.json")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def serialize(groups):
    return b"".join(x.to_bytes(11,"little") for label in NAMES for row in groups[label] for x in row)


def unpack(blob):
    size=11*(k.W*2+19600)
    check(len(blob)==size*2)
    result={}
    for i,label in enumerate(NAMES):
        b=blob[i*size:(i+1)*size]
        cut=[int.from_bytes(b[j:j+11],"little") for j in range(0,size,11)]
        check(max(cut)<=scale)
        result[label]=cut[:k.W],cut[k.W:k.W*2],cut[k.W*2:]
    return result


def ordering(groups):
    h=k.high([groups[name][0] for name in NAMES])
    j=k.high([groups[name][2] for name in NAMES])
    return h,j


def budget(groups):
    previous=0
    h,j=ordering(groups)
    stats=[]
    for nh,nj in BUDGETS:
        check(nh*nj>previous)
        row=dict(local=nh,peer=nj,cells=nh*nj)
        for key,(local,positive,rank) in groups.items():
            x=sum(local[i] for i in h[:nh])
            y=sum(rank[i] for i in j[:nj])
            z=sum(positive[i] for i in h[:nh])
            row[key]=dict(history=x,rank=y,total=x*y//scale,positive=z*y//scale)
        stats.append(row)
        previous=nh*nj
    return stats


def integrate(fn,states,size,projection,law):
    unit=k.M*k.D**k.N
    flag=k.terms(projection,size)
    coefficient,digest=k.extract(fn,flag,k.N)
    weight,gross=[0]*k.W,[0]*k.W
    audit=sha256()
    for z,prior in enumerate(k.PRIOR):
        fractions=k.factors(size,z)
        rows,counts=k.evaluate(coefficient,fractions,states,k.N)
        exact=k.previous.bit.histogram(law[(size-1)*96+z].tolist(),k.D,k.N)
        check(counts==exact and sum(rows)==unit)
        for x in counts:
            audit.update(x.to_bytes((unit.bit_length()+7)//8,"little"))
        gain=report.lag.r.e.g.prev.old.gain(z,size)
        value=max(0,gain*report.lag.r.e.UNIT)
        check(int(value)==value)
        for j,p in enumerate(rows):
            q=prior*p
            weight[j]+=q
            gross[j]+=int(value)*q
    check(sum(weight)==unit*576 and sum(gross)>0)
    proof=dict(size=size,coefficient=digest,letters=audit.hexdigest(),
               nonzero=sum(x>0 for x in coefficient),peak=max(coefficient).bit_length())
    return (weight,gross),proof


def aggregate(items,states):
    unit=k.M*k.D**k.N*576*len(items)
    mass=[sum(x) for x in zip(*(v[0] for v in items),strict=True)]
    cost=[sum(x) for x in zip(*(v[1] for v in items),strict=True)]
    den=unit*report.lag.r.e.UNIT
    check(sum(mass)==unit and sum(cost)<den)
    positive=Q(sum(cost),den)
    signals=[0]*4
    for h,p in zip(states,mass,strict=True):
        signals[int(h[4]>=1)+int(h[4]>=2)+int(h[4]>=6)]+=p
    local=k.quantized(mass,unit)
    gross=k.quantized(cost,den)
    ranks=k.peers(signals,unit)
    check(len(ranks)==19600 and scale-sum(local)<=k.W)
    report_=dict(history=k.digest(local),weighted=k.digest(gross),peer=k.digest(ranks),
                 history_loss=scale-sum(local),peer_loss=scale-sum(ranks),positive=str(positive),
                 weighted_loss=str(positive-Q(sum(gross),scale)))
    return (local,gross,ranks),report_


def run():
    launch=t.start()
    source=identity()
    projection,law=k.public()
    states=k.states(32)
    check(len(states)==k.W and sum(k.PRIOR)==576)
    for j,h in enumerate(states):
        check(fit.b.q.c.unpack(j.to_bytes(2,"little"))==h)
    clock=dict(setup=t.elapsed(launch),components={})
    pieces=[]
    snapshots=[]
    with k.compiled() as (fn,compiler):
        for size in (1,2,3):
            start=t.start()
            terms,proof=integrate(fn,states,size,projection,law)
            clock["components"][size]=t.elapsed(start)
            pieces.append(terms)
            snapshots.append(proof)
            print(size,proof,flush=True,file=sys.stderr)
    groups={}
    summary={}
    for i,name in enumerate(NAMES):
        groups[name],summary[name]=aggregate(pieces[:1+2*i],states)
    raw=serialize(groups)
    check(unpack(raw)==groups)
    profile=budget(groups)
    check(source==identity())
    clock["total"]=t.elapsed(launch)
    return dict(files=source,scale=scale,sources=snapshots,proof=summary,compiler=compiler,
                table=t.metadata(raw),coverage=profile),raw,clock


if __name__=="__main__":
    report_,raw,clock=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    with Path(sys.argv[2]).open("xb") as out:
        out.write(raw)
    print(json.dumps(report_,indent=2,sort_keys=True))
