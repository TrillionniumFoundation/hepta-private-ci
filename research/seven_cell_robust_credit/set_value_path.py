"""Which decisions are reachable from the same conditional distribution? Exposed B, C, S only."""
from collections import Counter
from fractions import Fraction
from math import lcm
from pathlib import Path
import json
import sys

from set_value_fit import inputs,posterior
from set_value_math import D,MASS,direct,parts
from set_value_predict import METHODS,fitted,read
from set_value_score import actual,validate
from sense_prepare import HERE,check,digest,dump,pin,put

SCALE = D*MASS
LOCKED = dict(B="66eb2ebb9730deb8772ec22ab5ee325618090d7f53d4bfaafaeb299039928e8e",
              C="f24dee5460b3809a65bd93fdf5d3e4f145fd38e9d06f8e1706503f11d05840a4",
              S="c53d275feb6710c6c859e1e3d00b84c03c9145d2dde6e512c2955f120739ab9e")


def order(z):
    return z.bit_count(),parts(z)


def upper(rows):
    # Lines a+bx. Keep even point winners, x=0, x=1, and coincident ties.
    best = {}
    for a,b,z in rows:
        if b not in best or (-a,order(z)) < (-best[b][0],order(best[b][1])):
            best[b] = a,z
    result = []
    for b,(a,z) in best.items():
        start,end = Fraction(0),Fraction(1)
        for d,(c,_) in best.items():
            if b>d:
                start = max(start,Fraction(c-a,b-d))
            if b<d:
                end = min(end,Fraction(c-a,b-d))
            if start>end:
                break
        if start<=end:
            result.append((a,b,z))
    return sorted(result,key=lambda v:order(v[-1]))


def pieces(law,n):
    blank = D*law.get(0,0)
    base = []
    # The zero-mass lines coincide at x=1. Their best intercept and best tie suffice.
    default = None
    for z in range(1,1<<n):
        score = direct(z,law)[0]-blank
        mass = law.get(z,0)
        row = score,D*mass-blank-score,z
        if mass:
            base.append(row)
        else:
            if default is None or (-score,order(z))<(-default[0],order(default[2])):
                default = row
            if z==1:
                base.append(row)
    if default:
        base.append(default)
    return upper(base)


def choose(lines,u):
    if not lines:
        return None
    # Lines are already in the required tie order.
    return max(lines,key=lambda v:v[0]*u.denominator+v[1]*u.numerator)


def unpack(root,work,phase,model):
    check(phase in LOCKED and digest(HERE/f"set_value_{phase}.json")==LOCKED[phase],"score version")
    result = read(f"set_value_{phase}.json")
    note = read(f"set_value_forecast_{phase}.json")
    packet,_ = inputs(work/phase,phase)
    original,y,blocks,receipt = validate(root,phase,work/(phase+".out"))
    check(receipt==result["forecast"] and pin(dump(y))==result["labels"],"labels")
    n = len(y)
    check(n==note["n"]==result["units"] and len(blocks)==result["components"],"axis")
    group_scale = lcm(*(len(ids) for ids in blocks))
    weights = [0]*n
    for ids in blocks:
        for i in ids:
            weights[i] = group_scale//len(ids)
    check(sum(weights)==group_scale*len(blocks),"macro weights")
    audit,dist,shape = Counter(),Counter(),Counter()
    raw = []
    for i,(entry,row,target) in enumerate(zip(packet["inputs"],original,y,strict=True)):
        vector,votes = entry
        size = sum(t>=0 for t in votes)
        law = posterior(model,vector)["law"]
        check(pin(dump(law))==row["posterior"] and law.get(0,0)==row["empty"],"same distribution")
        lines = pieces(law,size)
        shape[len(lines)] += 1
        first = choose(lines,Fraction(0))
        best = first[2] if first else 0
        selected = best if first and first[0]>0 else 0
        check(selected==row["choices"]["joint"],"baseline reproduction")
        forecast = row["choices"]
        costs = [actual(forecast[k],target) for k in METHODS]
        check(costs[0]==actual(selected,target),"report")
        gate = (best if target else 0)
        induced = target&((1<<size)-1)
        emit = induced if selected and target else selected
        for label,act in (("joint",selected),("switch",gate),("content",emit),("visible",induced)):
            audit[label+"_hits"] += int(act==target)
            audit[label+"_sum"] += actual(act,target)
        audit["choice_sum"] += max(costs)
        audit["choice_hits"] += int(10000 in costs)
        audit["zero_support"] += int(target not in law)
        audit["zero_representable"] += int(target not in law and target==induced)
        audit["outside"] += int(target!=induced)
        audit["calls"] += int(bool(selected))
        audit["empty_weight"] += law.get(0,0)
        audit["empty"] += int(not target)
        audit["empty_brier"] += (law.get(0,0)-MASS*int(not target))**2
        audit["n"] += 1
        audit["subsets"] += 1<<size
        dist[str(min(9,10*law.get(0,0)//MASS))+"-n"] += 1
        dist[str(min(9,10*law.get(0,0)//MASS))+"-empty"] += int(not target)
        # Private intermediate. Contains score vectors, no prompts or tool names.
        raw.append([weights[i],target,lines,costs])
    check(audit["joint_sum"]==result["totals"]["joint"]["total"] and
          audit["joint_hits"]==result["totals"]["joint"]["hits"],"original use")
    check(audit["subsets"]==note["checks"]["subsets"] and audit["outside"]==0,"coverage")
    check(audit["switch_sum"]>=audit["joint_sum"] and audit["content_sum"]>=audit["joint_sum"],"bounds")
    info = dict(phase=phase,groups=len(blocks),group_weight=sum(weights),audit=audit,bins=dist,shapes=shape,
                brier=round(audit["empty_brier"]/(n*MASS**2),10),
                empty_forecast=round(audit["empty_weight"]/(n*MASS),10),
                empty_rate=round(audit["empty"]/n,10),packet=pin(dump(raw)))
    return raw,info


def run(root,work,out):
    model = fitted(work/"model")
    out.mkdir(mode=0o700)
    results = {}
    for phase in LOCKED:
        rows,info = unpack(root,work,phase,model)
        put(out/phase,dump(rows))
        results[phase] = info
    return dict(locked=LOCKED,scale=SCALE,methods=METHODS,results=results,source=digest(Path(__file__)),
                model=digest(work/"model"))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
