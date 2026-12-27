"""Per-query envelopes on the same finite next-group counterfactuals."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from time import process_time_ns,perf_counter_ns
import json
import sys

from .commit import elapsed
from .judge import restore
from .remaining import assemble,emit,replay
from .routes import CASES,HERE,valid,encode

STATS=("prefixes","mixed","ties","proposals","correct_potential","exact_hits",
       "exact_gross","relaxed_hits","relaxed_errors","relaxed_gross",
       "relaxed_harmed_units","relaxed_harmed_candidates","clairvoyant")


def trie(groups,ids,answers):
    links={}
    hits=Counter()
    counts=Counter()
    active=[]
    for idx,y in zip(ids,answers,strict=True):
        if not any(y):
            continue
        at=0
        for (h,_,unit,label),bit in zip(groups[idx],y,strict=True):
            at=links.setdefault((at,h),len(links)+1)
            if bit:
                counts[at]+=1
                hits[at]+=label
                active.append((at,idx,unit,label))
    safe={k for k,total in counts.items() if total==hits[k]}
    best={k for k,total in counts.items() if 5*hits[k]>total}
    gain=Counter()
    for k,i,unit,y in active:
        if k in best:
            gain[i,unit]+=5*y-1
    damaged=[i for (i,_),v in gain.items() if v<0]
    yes=sum(hits.values())
    certain=sum(counts[x] for x in safe)
    good=sum(hits[x] for x in best)
    error=sum(counts[x] for x in best)-good
    return [len(counts),sum(0<hits[k]<v for k,v in counts.items()),
            sum(5*hits[k]==v for k,v in counts.items()),len(active),yes,
            certain,4*certain,good,error,4*good-error,len(damaged),len(set(damaged)),4*yes]


def direct(groups,ids,answers):
    from itertools import groupby
    from operator import itemgetter
    import struct
    rows=[]
    for g,y in zip(ids,answers,strict=True):
        hlist=groups[g]
        wire=b"".join(struct.pack("<H",r[0]) for r in hlist)
        for i,a in enumerate(y):
            if a:
                _,_,unit,yes=hlist[i]
                rows.append((wire[:2+2*i],g,unit,yes))
    result=[0]*len(STATS)
    booked=Counter()
    for _,block in groupby(sorted(rows),itemgetter(0)):
        batch=list(block)
        pos=sum(b[-1] for b in batch)
        neg=len(batch)-pos
        result[0]+=1
        result[1]+=int(min(neg,pos)>0)
        result[2]+=int(4*pos==neg)
        result[3]+=len(batch)
        result[4]+=pos
        if neg==0:
            result[5]+=pos
            result[6]+=4*pos
        if 4*pos>neg:
            result[7]+=pos
            result[8]+=neg
            result[9]+=4*pos-neg
            for _,g,unit,yes in batch:
                booked[(g,unit)]+=4 if yes else -1
        result[12]+=4*pos
    result[10]=sum(n<0 for n in booked.values())
    result[11]=len({g for (g,_),v in booked.items() if v<0})
    return result


def evaluate(case,heads,groups,keys,orders,events,proof,bench):
    sums=[0]*len(STATS)
    weighted=[Fraction(0)]*len(STATS)
    state=sha256()
    n=q=0
    for i,(order,script) in enumerate(zip(orders,events,strict=True)):
        for ids,side,z,joint,charge in replay(case,heads,order,script,keys):
            emit(state,i,ids,side,z,joint,charge)
            row=trie(groups,ids,joint)
            valid(row==direct(groups,ids,joint))
            n+=len(ids)
            q+=1
            for j,x in enumerate(row):
                sums[j]+=x
                weighted[j]+=Fraction(x,len(ids))
    valid([state.hexdigest(),n,q,heads]==proof)
    answer={}
    den=CASES[case][4]
    for name,v in (("pairs",sums),("uniform",weighted)):
        fixed=Fraction(bench["prefix"][name][2])
        oracle=Fraction(bench["free"][name][2])
        fee=Fraction(bench["prefix"][name][9]) / den
        safe,relaxed=v[6],v[9]
        valid(fixed<=oracle<=v[12] and max(safe,fixed)<=relaxed<=v[12])
        answer[name]=dict(values=[str(x) for x in v],fee=str(fee),
            prefix=str(fixed),group_oracle=str(oracle),beats_oracle=safe>oracle,
            lower_net=str(max(fixed,safe)-fee),upper_net=str(relaxed-fee))
    return answer


def run(repo):
    actions=(HERE/"remaining_actions.json").read_bytes()
    prior=(HERE/"remaining_score.json").read_bytes()
    score=json.loads(prior)
    valid(score["source"]==sha256(actions).hexdigest())
    receipt=json.loads(actions)
    output={}
    for case,name,heads,groups,keys,orders,stream in assemble(restore(repo)):
        if name=="old" or case=="mms":
            continue
        result=evaluate(case,heads,groups,keys,orders,stream,receipt["entries"][case][name],
                        score["cases"][case][name])
        output.setdefault(case,{})[name]=result
        print(case,name,flush=True)
    return dict(source=sha256(prior).hexdigest(),fields=STATS,cases=output)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    result=run(Path(sys.argv[1]))
    for suffix,body in (("",result),("_time",elapsed(start,cpu))):
        with (Path(sys.argv[2])/("per_query"+suffix+".json")).open("xb") as f:
            f.write(encode(body))
