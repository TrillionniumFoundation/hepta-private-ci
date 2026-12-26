"""Verify the projected decision using as few supplementary scalar readings as possible."""
from collections import Counter
from fractions import Fraction
from math import comb
from pathlib import Path
import json
import sys

from set_value_surface import load_rows
from sharp_audit import outcome,read
from sharp_plan import retrieve
from sense_prepare import HERE,check,digest,dump,pin


def ranks(m,s,k):
    if k==0:
        return dict(expected="0",p95=0)
    check(1<=k<=s<=m,"stopping rank")
    # Exact order statistic of the kth decisive hit among s seen at random positions.
    den = comb(m,s)
    mass = {t:comb(t-1,k-1)*comb(m-t,s-k) for t in range(k,m-s+k+1)}
    expected = Fraction(sum(t*v for t,v in mass.items()),den)
    check(sum(mass.values())==den and expected==Fraction(k*(m+1),s+1),"hypergeometric identity")
    q = min(t for t in mass if sum(mass[v] for v in mass if v<=t)*20 >= 19*den)
    return dict(expected=str(expected),p95=q)


def replay(p,rows,range_scores,order,query):
    # The first prefix whose decision is invariant to every unobserved label.
    lower,upper = map(list,zip(*range_scores,strict=True))
    paid = []
    for step in range(len(order)+1):
        weak,strong = outcome(p,rows,upper),outcome(p,rows,lower)
        if weak["accept"]==strong["accept"]:
            return dict(calls=step,adopt=weak["accept"],proof=pin(dump(paid)),
                        worst=weak,best=strong)
        check(step<len(order),"unresolved after all calls")
        index = order[step]
        value = query(index)
        check(lower[index]<=value<=upper[index] and lower[index]<upper[index],"new information")
        lower[index] = upper[index] = value
        paid.append([index,value])
    raise ValueError("no decision")


def prove(phase,mode,source,bands,orders,prior):
    key = phase+"."+mode
    record = read("sharp_plan.json")["results"][key]
    check(record["orders"]==digest(orders/key),"frozen order")
    plans = json.loads((orders/key).read_bytes())
    arms,rows,info,table = retrieve(source,bands,phase,mode)
    check(phase=="C" or record["control"]=="majority","gate")
    j = arms.index(record["control"])
    limits = [x[j] for x in table]
    # Replay a hidden reviewer using prior results. Validate every label only on this side.
    archived = load_rows(prior,phase)
    observed = []
    for row,intervals,data in zip(rows,table,archived,strict=True):
        weight,target,options,truth = data
        check(weight==row[0] and truth[0]==row[3],"projection")
        check(all(l<=v<=h for (l,h),v in zip(intervals,truth,strict=True)),"all controls enclosed")
        observed.append(truth[j])
    oracle = outcome(phase,rows,observed)
    adopted = phase=="B"
    check(oracle["accept"]==adopted,"decisive control")
    unknown = plans["input"]
    check(unknown==[i for i,(l,h) in enumerate(limits) if l<h],"available")
    for order in plans.values():
        check(sorted(order)==unknown,"order")
    attempts = {k:replay(phase,rows,limits,order,observed.__getitem__) for k,order in plans.items()}
    check(all(r["adopt"]==adopted for r in attempts.values()),"same decision")
    before = info["arms"][record["control"]]
    joint = record["positive"]
    if joint is not None:
        check(joint["all_pass"],"positive realization")
    if before["state"]=="no":
        check(not adopted and record["status"]=="reject","forced rejection")
        need = 0
        productive = []
    else:
        check(joint is not None and record["status"]=="ambiguous","nontrivial")
        need = -before["worst"]["hits"] if adopted else before["best"]["hits"]+1
        productive = [i for i in unknown if limits[i][1]==10000 and (observed[i]!=10000)==adopted]
        check(need>=1,"binding hit constraint")
        if phase=="S":
            check(before["worst"]["gap"]>=0,"stress mean invariant")
        if phase=="C":
            check(need==1,"shared target refutes any zero-query rule")
        if phase=="B":
            check(all(observed[i]==0 for i in productive) and before["worst"]["weighted"]>=0 and
                  before["worst"]["gap"]+10000*need>=100*len(rows),"other margins")
    order = productive+[i for i in unknown if i not in productive]
    perfect = replay(phase,rows,limits,order,observed.__getitem__)
    check(perfect["calls"]==need and perfect["adopt"]==adopted,"matching certificate")
    return dict(control=record["control"],available=len(unknown),different=before["different"],
                full=oracle,minimum=need,qualified=len(productive),best=perfect,
                returned=Counter(observed[i] for i in unknown),
                random_hit=ranks(len(unknown),len(productive),need),orders=attempts)


def run(source,bands,orders,prior):
    outputs = {}
    for p in "BCS":
        for mode in ("open","closed"):
            outputs[p+"."+mode] = prove(p,mode,source,bands,orders,prior)
    return dict(inputs={k:digest(HERE/k) for k in ("sharp_plan.json","sharp_audit.json","sharp_audit.py",
        "sharp_plan.py","sharp_verify.py","set_value_path.json")},results=outputs)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
