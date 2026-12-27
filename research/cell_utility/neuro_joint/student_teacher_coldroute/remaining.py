"""Fork a common receiver just before the current group's first key."""
from copy import copy
from hashlib import sha256
from pathlib import Path
from struct import pack
from time import perf_counter_ns,process_time_ns
import json
import sys

from .adjacent import originals,vote
from .bridge import prepare
from .commit import elapsed
from .holdout import plans
from .leaf import Leaf,Selector
from .native import inventory
from .routes import HERE,CASES,valid,encode


def pin():
    files=("REMAINING.md","remaining.py","remaining_score.py","test_remaining.py",
           "holdout.py","defer_score.json","adjacent_heads.json","seed.txt")
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def alternatives(domain,leaf):
    """No labels enter. Querying an already-seen h is deterministic within a group."""
    virtual=copy(leaf)
    virtual.pending=[]
    virtual.cache={}
    decisions={}
    for group in domain:
        for h in group:
            if h not in decisions:
                decisions[h]=virtual.proposal(pack("<H",h))[0]
    return [bytes(map(decisions.__getitem__,group)) for group in domain]


def replay(case,heads,order,stream,keys):
    _,_,col,rate,_,mode,t,*_=CASES[case]
    gate=Selector(heads[:1] if heads[1]==-1 else heads,mode,t,consent=True,bind=True)
    engine=None
    reads=0
    for position,(prior,current,serials) in enumerate(stream):
        remaining=order[position:]
        first=remaining[0]
        if not prior or heads==[-1,-1]:
            if not prior:
                gate.observe(b"\x00")
                if mode=="count":
                    for _ in range(len(current)//2):
                        gate.cold_query()
            cold=8*rate if col==7 and heads!=[-1,-1] else 0
            yield remaining,0,-1,[b""]*len(remaining),[cold]*len(remaining)
            continue
        if engine is None:
            gate.observe(b"\x01")
            engine=Leaf(gate.choice,consent=True,bind=gate.choice%12>=4)
        z,body=vote(prior,gate.choice)
        reads+=body[0]
        engine.accept(body)
        proposed=alternatives([keys[q] for q in remaining],engine)
        anchor=bytes(engine.proposal(current[i:i+2])[0] for i in range(0,len(current),2))
        valid(proposed[0]==anchor)
        engine.finish(serials if engine.index else b"")
        size=engine.footprint()[2]
        step=(7 if engine.kind in (3,5) else 5) if engine.index else 0
        storage=[size+step*(len(keys[q])-len(keys[first])) for q in remaining]
        bills=[rate*(reads if col==2 else s+8) for s in storage]
        yield remaining,heads.index(gate.choice),z,proposed,bills


def emit(state,i,ids,side,z,proposed,bills):
    state.update(bytes([i,side,len(ids)])+bytes(ids))
    state.update(pack("<h",z))
    for answers,price in zip(proposed,bills,strict=True):
        state.update(pack("<HI",len(answers),price)+answers)


def assemble(archive):
    for case,(domain,*_) in CASES.items():
        groups=archive[domain]
        keys=[tuple(item[0] for item in q) for q in groups]
        base=originals(domain,len(groups))
        stream=[prepare([groups[q] for q in row]) for row in base]
        for name,heads in plans(case).items():
            yield case,name,heads,groups,keys,base,stream


def create(repo):
    entries={}
    for case,name,heads,_,keys,base,stream in assemble(inventory(repo)):
        state=sha256()
        pairs=count=0
        for i,(order,script) in enumerate(zip(base,stream,strict=True)):
            for query in replay(case,heads,order,script,keys):
                emit(state,i,*query)
                count+=1
                pairs+=len(query[0])
        entries.setdefault(case,{})[name]=[state.hexdigest(),pairs,count,heads]
        print(case,name,flush=True)
    return dict(files=pin(),entries=entries)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    table=create(Path(sys.argv[1]))
    for suffix,body in (("",table),("_time",elapsed(start,cpu))):
        with (Path(sys.argv[2])/("remaining_actions"+suffix+".json")).open("xb") as f:
            f.write(encode(body))
