"""Strictly cut training support before the held-out fault group."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from random import Random
from struct import pack
from time import perf_counter_ns,process_time_ns
import json
import sys

from .adjacent import originals,vote,unit_stats
from .bridge import prepare
from .commit import elapsed
from .defer import scenario,online
from .defer_pack import write,read,header,enabled
from .leaf import Selector,Leaf
from .native import inventory
from .routes import CASES,HERE,SIZES,encode,valid

SCHEMES=("Z","Z+at","Z+past")
TRIALS=("strict","seen","shuffle","replace","repeat")
BASE=("all","silent")
BILL=("reads","packets","bindings","updates","writes","persistent")


@dataclass(frozen=True)
class Observation:
    group:int
    side:int
    ordinal:int
    prefix:tuple|None
    answers:bytes
    ledger:tuple
    rows:int

    def key(self,scheme):
        valid(scheme in SCHEMES and self.prefix)
        if scheme=="Z":
            return (self.ordinal,)
        if scheme=="Z+at":
            return self.ordinal,self.prefix[-1]
        return self.ordinal,*self.prefix


def plans(case):
    _,models=scenario()
    arms={"old":models[case]["heads"]}
    for mask in range(1,8):
        quota=tuple((12//mask.bit_count())*int(bool(mask&1<<i)) for i in range(3))
        j=next(j for j,s in enumerate(SIZES) if tuple(s)==quota)
        arms[str(mask)]=[12*j+1,-1]
    return arms


def trace(order,stream,heads,case):
    if heads==[-1,-1]:
        return [Observation(g,0,-1,None,b"",(0,)*6,len(x[1])//2)
                for g,x in zip(order,stream,strict=True)]
    mode,t=CASES[case][5:7]
    active=heads[:1] if heads[1]==-1 else heads
    gate=Selector(active,mode,t,consent=True,bind=True)
    engine=None
    cost=1
    paid=links=branch=0
    frames=[]
    for idx,(prior,keys,serials) in zip(order,stream,strict=True):
        length=len(keys)//2
        if not prior:
            valid(gate.observe(b"\x00") is None)
            if mode=="count":
                for _ in range(length):
                    gate.cold_query()
            cost+=1
            rec=Observation(idx,0,-1,None,bytes(length),(0,cost,0,0,0,0),length)
        else:
            if engine is None:
                valid(gate.observe(b"\x01") is not None)
                branch=active.index(gate.choice)
                engine=Leaf(gate.choice,consent=True,bind=gate.choice%12>=4)
            z,packet=vote(prior,gate.choice)
            engine.accept(packet)
            votes=bytes(engine.proposal(keys[i:i+2])[0] for i in range(0,len(keys),2))
            engine.finish(serials if engine.index else b"")
            links+=len(serials) if engine.index else 0
            cost+=len(packet)
            paid+=packet[0]
            rec=Observation(idx,branch,z,online(keys,votes),votes,
                            (paid,cost,links,*engine.footprint()),length)
        frames.append(rec)
    return frames


def select(records,g,scheme):
    m=next(i for i,row in enumerate(records) if row.group==g)
    if scheme=="repeat":
        return records
    if scheme=="replace" and m:
        return records[:m-1]+records[m:m+1]
    return records[:m]


def total(cost,row):
    cost.update(dict(zip(BILL,row.ledger,strict=True)))


def support(train,g,trial,groups):
    features=[]
    outcomes=[]
    fee=Counter()
    for frames in train:
        selected=select(frames,g,trial)
        if selected:
            total(fee,selected[-1])
        for r in selected:
            fee["groups"]+=1
            fee["query_rows"]+=r.rows
            if r.prefix:
                features.append(r)
                if trial=="seen":
                    outcomes.append((True,False))
                else:
                    gross,harm=unit_stats(groups[r.group],r.answers)
                    outcomes.append((gross>0,harm>0))
                    fee["supervised_rows"]+=r.rows
    fee["proposing"]+=len(features)
    if trial=="shuffle":
        Random(0).shuffle(outcomes)
    return list(zip(features,outcomes,strict=True)),fee


def fit(support,method):
    safe=[set(),set()]
    reject=[set(),set()]
    known=[set(),set()]
    for row,(pos,unsafe) in support:
        key=row.key(method)
        side=row.side
        known[side].add(key)
        if pos:
            safe[side].add(key)
        if unsafe:
            reject[side].add(key)
    return [a-b for a,b in zip(safe,reject,strict=True)],known


def billpack(case,heads,method,good):
    packet=write(case,heads,method,good)
    valid(read(case,heads,method,packet)==good)
    if packet or heads==[-1,-1]:
        return packet
    return header(case,heads,method)[:7]+b"\x00"


def application(r,method,good,known):
    if not r.prefix:
        return False,False
    a,b=r.side,r.ordinal
    return enabled(b,r.prefix,method,good[a]),r.key(method) in known[a]


def commit(rows,heads,case,groups,judge=None):
    state=sha256()
    costs={trial:Counter() for trial in TRIALS}
    traces={trial+"/"+k:Counter() for trial in TRIALS for k in SCHEMES}
    traces.update({a:Counter() for a in BASE})
    n=len(groups)
    for p in (0,1):
        train,test=rows[1-p::2],rows[p::2]
        for g in range(n):
            state.update(bytes([p,g]))
            scoring=[next(r for r in frame if r.group==g) for frame in test]
            for r in scoring:
                prefix=r.prefix or ()
                state.update(pack("<BhH6I",r.side,r.ordinal,len(prefix),*r.ledger))
                state.update(pack("<"+"H"*len(prefix),*prefix))
                state.update(pack("<H",len(r.answers))+r.answers)

            def record(tag,packet,good=None,known=None,method=None):
                tally=traces[tag]
                state.update(pack("<I",len(packet))+packet)
                if good is not None:
                    tally["entries"]+=sum(map(len,good))
                tally["table_bytes"]+=len(packet)
                flags=bytearray()
                for j,r in enumerate(scoring):
                    if good is None:
                        on=seen=bool(r.prefix) and tag=="all"
                    else:
                        on,seen=application(r,method,good,known)
                    if tag!="silent":
                        total(tally,r)
                        tally["loaded"]+=len(packet)
                    flags.append(int(on)+2*int(seen))
                    tally.update(tests=1,proposals=int(bool(r.prefix)),covered=int(seen),
                                 shown=int(on),alerts=sum(r.answers) if on else 0)
                    if judge is not None:
                        judge(tag,r,on,2*j+p,len(packet))
                state.update(flags)
            record("silent",b"")
            packet=header(case,heads,"Z")[:7]+b"\xff" if heads!=[-1,-1] else b""
            record("all",packet)
            for trial in TRIALS:
                pool,cost=support(train,g,trial,groups)
                costs[trial].update(cost)
                for method in SCHEMES:
                    good,known=fit(pool,method)
                    packet=billpack(case,heads,method,good)
                    record(trial+"/"+method,packet,good,known,method)
    return dict(actions=state.hexdigest(),support=costs,fees=traces,heads=heads)


def emissions(archive):
    for case,(topic,*_) in CASES.items():
        groups=archive[topic]
        orders=originals(topic,len(groups))
        events=[prepare([groups[j] for j in o]) for o in orders]
        for name,heads in plans(case).items():
            data=[trace(o,s,heads,case) for o,s in zip(orders,events,strict=True)]
            yield case,name,groups,data,heads


def pins():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in (
        "HOLDOUT.md","holdout.py","holdout_score.py","test_holdout.py",
        "adjacent_heads.json","defer.py","defer_pack.py","leaf.py","seed.txt")}


def main(repo):
    result={}
    for case,name,groups,data,heads in emissions(inventory(repo)):
        result.setdefault(case,{})[name]=commit(data,heads,case,groups)
        print(case,name,flush=True)
    return dict(files=pins(),cases=result)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    book=main(Path(sys.argv[1]))
    for suffix,record in (("",book),("_time",elapsed(start,cpu))):
        with (Path(sys.argv[2])/("holdout_actions"+suffix+".json")).open("xb") as f:
            f.write(encode(record))
