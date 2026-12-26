"""Integrate all prior public evidence states, without panel seeds or activities."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from . import packet as p

HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","packet.py","fit.py","test_packet.py",
       "../student_teacher_crossblind/PLAN.md","../student_teacher_crossblind/trained.json")
TEACHERS=("gpt","claude","o4","mix0","mix1","mix2")
K=(0,1,2,4,8,12)
MAPS=tuple(tuple(1 if i in yes else -1 for i in range(4)) for yes in combinations(range(4),2))
EVENTS=((0,2),(1,3),(-1,1),(p.PROOF,2))
ZERO=(0,0,0,0)
check=p.check
M=4*8**9
SCALE=8*M


def sign(x):
    return (x>0)-(x<0)


def priors():
    source=json.loads((HERE/FILES[-1]).read_bytes())
    tables={}
    for tag in TEACHERS:
        model=source["models"][tag]
        table=tuple(sign(sum(v)) for v in zip(*model["local_differences"],strict=True))
        check(table==tuple(model["signs"]))
        tables[tag]=table
    return tables


def histories(one):
    # Work in coordinates relative to each old word's true sign. This is an integration
    # change of variables. Decoder messages below use absolute, observable states.
    active=Counter({ZERO:1})
    for n in range(max(K)+1):
        if n in K:
            if one and n:
                combined=Counter()
                for h,count in active.items():
                    for j in range(4):
                        key=ZERO[:j]+(h[0],)+ZERO[j+1:]
                        combined[key]+=count
                check(sum(combined.values())==4*8**n)
                yield n,combined
            else:
                check(sum(active.values())==(8 if one else 32)**n)
                yield n,active
        if n==max(K):
            break
        nxt=Counter()
        for row,w in active.items():
            for t in range(1 if one else 4):
                for e,mass in EVENTS:
                    v=p.step(row[t],e)
                    nxt[row[:t]+(v,)+row[t+1:]]+=mass*w
        active=nxt


def current():
    # Current episodes fill t=0,3,6,9 prior slots. A conclusive current observation
    # overrides even a conclusive past-group transfer, including after a sign change.
    states=Counter({0:1})
    terms=Counter()
    for t in range(10):
        if t%3==0:
            for s,v in states.items():
                terms[s]+=v*8**(9-t)
        nxt=Counter()
        for s,v in states.items():
            for x,c in EVENTS:
                nxt[p.step(s,x)]+=v*c
        states=nxt
    check(sum(terms.values())==M)
    return terms


def utility(terms):
    return [4*M+sum(m*p.decide(b,s) for s,m in terms.items()) for b in range(39)]


def likelihood(z,theta):
    # Conditional independence and the 3:1 weak likelihood suffice even after
    # conditioning on a specific sequence of cue numbers.
    if any(abs(x)==p.PROOF and x*y<0 for x,y in zip(z,theta,strict=True)):
        return 0
    return 3**sum(max(0,x*y) for x,y in zip(z,theta,strict=True) if abs(x)!=p.PROOF)


def relative_odds(z,truth,allowed):
    # Recover absolute messages before considering hypotheses; truth labels are
    # used only to rotate the final odds to the evaluation coordinate.
    evidence=tuple(x*y for x,y in zip(z,truth,strict=True))
    masses=[0,0]
    for candidate in allowed:
        masses[int(candidate[0]==truth[0])]+=likelihood(evidence,candidate)
    return masses[1],masses[0]


def weights(table,truth,i):
    return tuple(sorted(table[i]*table[j]*truth[i]*truth[j] for j in range(4) if i!=j))


def typed(states,k,one,train,t,v):
    # For expected values, exchangeability of relative histories makes word 0 representative.
    # The public receipt also verifies this symmetry after permuting each source coordinate.
    identity=(1,1,-1,-1)
    streams={name:[0,0] for name in ("none","same","balanced","known_partition","oracle")}
    forms={weights(table,g,i) for g in MAPS for table in train.values() for i in range(4)}
    forms.add((-1,1,1))
    gains={w:[0,0] for w in forms}
    total=sum(states.values())
    for z,num in states.items():
        raw=tuple(x*y for x,y in zip(z,identity,strict=True))
        body=p.encode(raw,k,one)
        check(p.decode(body,k,one)==raw)
        a=z[0]
        left,right=(1,0) if a==p.PROOF else (3**max(a,0),3**max(-a,0))
        same=p.bucket(left,right)
        joint=p.bucket(*relative_odds(z,identity,MAPS))
        axis=p.bucket(*relative_odds(z,identity,(identity,tuple(-x for x in identity))))
        for label,code in (("none",19),("same",same),("balanced",joint),("known_partition",axis)):
            streams[label][0]+=num*v[code]
            streams[label][1]+=num*v[38-code]
        if a!=p.PROOF:
            zsign=[sign(i) for i in z[1:]]
            for perm in forms:
                hint=sign(sum(q*w for q,w in zip(perm,zsign,strict=True)))
                gains[perm][0]+=num*(t[-a] if abs(a)<=9 else 0)*hint
                gains[perm][1]-=num*(t[a] if abs(a)<=9 else 0)*hint
    streams["oracle"]=[total*v[38]]*2
    table={label:[F(a,total*SCALE),F(b,total*SCALE)] for label,(a,b) in streams.items()}
    def improve(key):
        return [x+F(dx,total*SCALE) for x,dx in zip(table["same"],gains[key],strict=True)]
    table["opposite"]=improve((-1,1,1))
    aggregate={}
    for mapping in MAPS:
        code="".join("+" if x==1 else "-" for x in mapping)
        record={}
        for teacher,prior in train.items():
            policies=[improve(weights(prior,mapping,i)) for i in range(4)]
            record[teacher]=[sum(v)/4 for v in zip(*policies,strict=True)]
        record["mixed"]=[sum(v)/3 for v in zip(*(record[k] for k in TEACHERS[3:]),strict=True)]
        aggregate[code]=record
    summary={}
    for j,label in enumerate(("stable","inverted")):
        results={name:[z[j]]*6 for name,z in table.items()}
        for q in (*TEACHERS,"mixed"):
            results[q]=[r[q][j] for r in aggregate.values()]
        summary[label]={name:dict(minimum=min(z),mean=sum(z)/6,main=z[0],maximum=max(z))
                        for name,z in results.items()}
        if label=="stable":
            check(all(row["mean"]<=table["balanced"][0] for key,row in summary[label].items()
                      if key not in ("known_partition","oracle")))
    return dict(symmetric=table,per_mapping=aggregate,expected=summary,states=len(states),
                weight=total,per_message_headerless=len(body))


def prices(row,k):
    stable,inverted=(row["expected"][j] for j in ("stable","inverted"))
    charges={}
    for name in ("same","opposite","balanced","known_partition","mixed"):
        comparisons={}
        for other in ("none","same"):
            s=12*(stable[name]["main"]-stable[other]["main"])
            r=12*(inverted[name]["main"]-inverted[other]["main"])
            amount=F(2*k,25) if other=="none" else F(0)
            comparisons[other]=dict(gain=s,shifted=r,
                crossing=(s/(s-r) if s!=r else None),
                first_profitable_frozen=int(amount//s)+1 if s>0 else None,
                acquisition_cost=amount)
        charges[name]=comparisons
    return charges


def widths(k,one):
    size=p.universe(k,one)
    octets=((size-1).bit_length()+7)//8
    for word in range(size):
        frame=word.to_bytes(octets,"big")
        check(p.encode(p.decode(frame,k,one),k,one)==frame)
    return dict(vectors=size,bytes=octets,source_bytes=k,installation_to_three=3*octets,
              alternative_bucket_to_three=(3 if k else 0),sync_per_group=18)


def run():
    start=process_time_ns(),perf_counter_ns()
    files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    train=priors()
    events=current()
    v=utility(events)
    panels={}
    for kind,one in (("one_group",True),("independent_groups",False)):
        details={}
        for k,history in histories(one):
            # The multiset argument for the tie-only guard relies on permutation invariance.
            for state,n in history.items():
                check(all(history[state[:j]+(state[j+1],state[j])+state[j+2:]]==n for j in range(3)))
            panel=typed(history,k,one,train,events,v)
            charge=prices(panel,k)
            size=widths(k,one)
            check(size["bytes"]==panel["per_message_headerless"])
            details[k]=dict(panel=panel,charge=charge,wire=size)
        panels[kind]=details
    check(panels["one_group"][1]==panels["independent_groups"][1])
    return dict(files=files,models=train,panels=panels),dict(total=[process_time_ns()-start[0],
                       perf_counter_ns()-start[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    data,timing=run()
    with Path(sys.argv[1]).open("x") as output:
        print(json.dumps(timing,sort_keys=True,indent=2),file=output)
    print(json.dumps(data,sort_keys=True,indent=2,default=str))
