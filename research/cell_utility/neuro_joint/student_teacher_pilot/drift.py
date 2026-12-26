"""Predeclared change points and a dependence witness from binary marginal constraints."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import combinations
import json

from . import solve as s

b,HERE,check=s.b,s.HERE,s.check
FILES=("PLAN.md","selection.json","tree.py","drift.py","test_drift.py","solve.py",
       "../student_teacher_confirm/results.json","../student_teacher_confirm/audit.py")
BREAKS=(1,4,8,16)


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def measures(policy,initial,later,t):
    result=b.moments(policy,[initial]*t+[later]*(b.LAST-t))
    post=sum((b.EPOCH-max(i,t))*w for i,w in enumerate(result["positive"]))
    check(0<=post<=b.EPOCH-t and post<=result["active"])
    return dict(term=result["declare"],active=result["active"],sent=result["sent"],
                future_fraction=post/(b.EPOCH-t),past_fraction=(result["active"]-post)/t,
                shifted=post)


def changes(policy,bands):
    record={}
    for correlated in ("hidden","one"):
        for separate in ("independent","sizes"):
            for old,new in ((correlated,separate),(separate,correlated)):
                sequence={}
                for t in BREAKS:
                    low,high=[measures(policy,u,v,t) for u,v in zip(bands[old],bands[new],strict=True)]
                    sequence[t]={key:s.span(v,high[key]) for key,v in low.items()}
                record[old+"_to_"+new]=sequence
    return record


def exchangeable(policy,p):
    check(0<p<Q(1,10))
    full=b.decision(policy,[1]*b.LAST)
    zero=b.decision(policy,[0]*b.LAST)
    check(not zero[0] and full[0])
    # With probability M*p/k, place k successes uniformly among M positions.
    # Otherwise return the zero path. Every bit still has marginal p.
    proposal=[]
    for k in range(1,b.LAST+1):
        weight=p*b.LAST/k
        check(weight<=1)
        accepted=0
        count=0
        active=0
        for indices in combinations(range(b.LAST),k):
            bits=[0]*b.LAST
            for i in indices:
                bits[i]=1
            declared,used,_=b.decision(policy,bits)
            count+=1
            active+=used
            accepted+=declared
        probability=weight*accepted/count
        check(weight*k/b.LAST==p)
        proposal.append((probability,k,count,accepted,weight,weight*active/count))
    top,k,n,hits,weight,active=max(proposal)
    # Fully shared outcomes are the k=M case.
    check(proposal[-1][0]==p)
    return dict(marginal=str(p),shared=dict(declare=str(p),active=str(p*full[1])),
                example=dict(count=k,probability=str(weight),words=n,positives=hits,
                             declare=str(top),active=str(active),violation=top>b.LEVEL))


def synchronize(policy,p):
    # A rotation of the success locations on the first m steps, with a separate tail mass.
    # There is no need for the unknown mechanism to satisfy more than its one-step marginals.
    proposals=[]
    for m in range(1,b.LAST+1):
        for k in range(1,m+1):
            mass=p*m/k
            if mass+p>1:
                continue
            opens=0
            for start in range(m):
                word=[int((j-start)%m<k) if j<m else 0 for j in range(b.LAST)]
                opens+=b.decision(policy,word)[0]
            tail=[int(j>=m) for j in range(b.LAST)]
            prob=mass*opens/m+p*b.decision(policy,tail)[0]
            check(mass*k/m==p)
            proposals.append((prob,m,k,opens,mass))
    top,m,k,opens,mass=max(proposals)
    return dict(count=k,length=m,probability=str(mass),successes=opens,tail=str(p),
                declare=str(top),violation=top>b.LEVEL)


def run():
    files=identity()
    selection=json.loads((HERE/"selection.json").read_bytes())
    check(selection["files"]==s.identity())
    rates,digest=s.rates()
    check(rates==selection["rates"] and digest==selection["signal"])
    proof=json.loads((HERE/"../student_teacher_confirm/results.json").read_bytes())
    lower=Q(proof["primary"]["lower"])
    check(lower==Q(423817,10**9))
    output={}
    for key,entry in (("adaptive",selection["adaptive"]["selected"]),("fixed",selection["fixed"]["best"])):
        policy=entry["policy"]
        check(b.monotone(policy)==entry["coverage"])
        guaranteed=Q(entry["states"]["hidden"]["active"][0],s.GRID)*lower/b.EPOCH
        samples={}
        for name in ("independent","sizes"):
            interval=rates[name]
            samples[name]=[dict(exchangeable=exchangeable(policy,Q(p,b.SCALE)),
                                rotated=synchronize(policy,Q(p,b.SCALE))) for p in interval]
        output[key]=dict(changes=changes(policy,rates),dependent=samples,
                         scaled_existing_lower=str(guaranteed))
    check(files==identity())
    return dict(files=files,scale=s.GRID,stress=output)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
