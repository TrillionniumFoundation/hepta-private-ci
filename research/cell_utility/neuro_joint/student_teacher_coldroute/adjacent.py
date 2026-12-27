"""Compile the two-side table and bind every one-swap action before scoring."""
from collections import Counter
from hashlib import sha256
from math import prod
from pathlib import Path
from struct import pack,unpack
from time import process_time_ns,perf_counter_ns
import sys
import json

from .bridge import prepare
from .commit import elapsed
from .family_report import tables,baselines
from .leaf import Leaf
from .native import inventory
from .orders import draws,seed_for
from .routes import HERE,CASES,SIZES,valid,encode

KEY="switched/split/bound/triple/frozen/paid"
FILES=("ADJACENT.md","adjacent.py","adjacent_score.py","test_adjacent.py",
       "shared.json","fresh_actions.json","family_scores.json","seed.txt")


def locked():
    return {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}


def originals(topic,n):
    keys=list(draws(n,topic,"fresh",seed_for("fresh")))
    records=json.loads((HERE/"fresh_actions.json").read_bytes())["cases"][topic][1]
    valid(all([sha256(bytes(q)).hexdigest(),r]==rec[:2] for (q,r),rec in zip(keys,records,strict=True)))
    return [q for q,_ in keys]


def nearby(base):
    old=tuple(range(len(base[0])))
    seen={old,old[::-1]}
    for key in base:
        seen.update([key,key[::-1]])
    for i,order in enumerate(base):
        for j in range(len(order)-1):
            key=order[:j]+(order[j+1],order[j])+order[j+2:]
            if key not in seen:
                seen.update([key,key[::-1]])
                yield i,j,key


def start(stream,case):
    mode,limit=CASES[case][5:7]
    value=0
    for i,(previous,keys,_) in enumerate(stream):
        if previous:
            return int((value<=limit) if mode!="short" else (value>limit)),i
        value=min(255,value+(len(keys)//2 if mode=="count" else 1))
    raise ValueError("insufficient prefix")


def width(head):
    return (prod(v+1 for v in SIZES[head//12])+7)//8 if head>=0 else 0


def serialize(heads,case,masks):
    if heads==[-1,-1]:
        return ""
    mode,limit=CASES[case][5:7]
    packet=pack("<BBhhBB",("short","long","count").index(mode),limit,*heads,0,1)
    return (packet+b"".join(v.to_bytes(width(i),"little") for i,v in zip(heads,masks,strict=True))).hex()


def read_model(packet,case):
    if not packet:
        return [-1,-1],[0,0]
    raw=bytes.fromhex(packet)
    _,_,l,r,_,_=unpack("<BBhhBB",raw[:8])
    valid(-1<=l<len(SIZES)*12 and -1<=r<len(SIZES)*12)
    a,b=int.from_bytes(raw[8:8+width(l)],"little"),int.from_bytes(raw[8+width(l):],"little")
    valid(serialize([l,r],case,[a,b])==packet)
    return [l,r],[a,b]


def vote(previous,code):
    shares=SIZES[code//12]
    x=0
    payload=b""
    for j,n in enumerate(shares):
        rows=previous[j][n]
        payload+=rows
        x+=sum(rows[2::5])*prod(k+1 for k in shares[:j])
    return x,bytes([sum(shares)])+payload


def execute(stream,code,mask=None):
    if code<0:
        return [(-1,b"",b"") for x in stream],[0]*6
    engine=Leaf(code,consent=True,bind=code%12>=4)
    blocks=[]
    reads=packet_bytes=bindings=0
    for prior,keys,serials in stream:
        if prior:
            ordinal,body=vote(prior,code)
            opened=mask is None or bool((mask>>ordinal)&1)
            engine.accept(body)
            answers=bytes(engine.proposal(keys[j:j+2])[0] for j in range(0,len(keys),2))
            engine.finish(serials if engine.index else b"")
            reads+=body[0]
            bindings+=len(serials) if engine.index else 0
            if not opened:
                answers=bytes(len(answers))
        else:
            ordinal,body,answers=-1,bytes([0]),bytes(len(keys)//2)
        packet_bytes+=len(body)
        blocks.append((ordinal,body,answers))
    return blocks,[reads,packet_bytes+1,bindings,*engine.footprint()]


def unit_stats(group,actions):
    scores=Counter()
    for (_,_,unit,truth),a in zip(group,actions,strict=True):
        scores[unit]+=a*(5*truth-1)
    return sum(scores.values()),sum(v<0 for v in scores.values())


def contract(case,gross,usage,model):
    _,_,col,rate,scale,*_=CASES[case]
    reads,_,_,_,_,storage=usage
    charge=reads if col==2 else storage+len(bytes.fromhex(model))
    return gross*scale-rate*charge


def learn(case,base,archive,heads,target):
    masks=[0,0]
    unsafe=[0,0]
    profiles=[]
    for order in base:
        groups=[archive[i] for i in order]
        stream=prepare(groups)
        side,_=start(stream,case)
        profiles.append(side)
        records,_=execute(stream,heads[side])
        for group,(ordinal,_,actions) in zip(groups,records,strict=True):
            if ordinal>=0:
                masks[side]|=1<<ordinal
                if unit_stats(group,actions)[1]:
                    unsafe[side]|=1<<ordinal
    packet=serialize(heads,case,[v&~bad for v,bad in zip(masks,unsafe)])
    registry,enable=read_model(packet,case)
    valid(registry==heads)
    total=wins=0
    for order,side,bench in zip(base,profiles,target,strict=True):
        groups=[archive[i] for i in order]
        records,usage=execute(prepare(groups),heads[side],enable[side])
        gross=0
        for group,(ordinal,_,actions) in zip(groups,records,strict=True):
            if ordinal>=0:
                value,harm=unit_stats(group,actions)
                valid(harm==0)
                gross+=value
        value=contract(case,gross,usage,packet)
        total+=value
        wins+=int(value>bench)
    return dict(packet=packet,heads=heads,training=[total,wins],sides=profiles)


def fit(repo):
    benchmark={case:baselines(page)[0].tolist() for case,page in tables()}
    plans=json.loads((HERE/"shared.json").read_bytes())["work"]
    entries={}
    for domain,archive in inventory(repo).items():
        base=originals(domain,len(archive))
        for case,(topic,_,col,rate,*_) in CASES.items():
            if topic==domain:
                expected=plans[case]["bounds"][KEY]["best"]
                model=learn(case,base,archive,expected[2:4],benchmark[case])
                valid(expected[:2]==model["training"])
                valid(expected[-1]==(rate*len(bytes.fromhex(model["packet"])) if col==7 else 0))
                entries[case]=model
    return dict(files=locked(),cases=entries)


def seal(state,i,j,key,model,side,wait,replies,usage):
    state.update(pack("<BBBBB",i,j,side,wait,len(key))+bytes(key))
    state.update(bytes.fromhex(model))
    state.update(pack("<6I",*usage))
    for ordinal,packet,out in replies:
        state.update(pack("<hHH",ordinal,len(packet),len(out))+packet+out)


def commit(repo):
    raw=(HERE/"adjacent_heads.json").read_bytes()
    catalogue=json.loads(raw)
    valid(catalogue["files"]==locked())
    output={}
    for topic,archive in inventory(repo).items():
        base=originals(topic,len(archive))
        cases=[name for name,meta in CASES.items() if meta[0]==topic]
        accounts={k:sha256() for k in cases}
        usage={k:[0]*6 for k in cases}
        kept=0
        for i,j,key in nearby(base):
            kept+=1
            groups=[archive[p] for p in key]
            stream=prepare(groups)
            for case in cases:
                packet=catalogue["cases"][case]["packet"]
                heads,masks=read_model(packet,case)
                side,wait=start(stream,case)
                records,ledger=execute(stream,heads[side],masks[side])
                seal(accounts[case],i,j,key,packet,side,wait,records,ledger)
                usage[case]=[a+b for a,b in zip(usage[case],ledger,strict=True)]
            if kept%500==0:
                print(topic,kept,flush=True)
        for case in cases:
            output[case]=dict(kept=kept,rejected=len(base)*(len(archive)-1)-kept,
                              totals=usage[case],digest=accounts[case].hexdigest())
    return dict(heads=sha256(raw).hexdigest(),actions=output)


if __name__=="__main__":
    start_time,cpu=perf_counter_ns(),process_time_ns()
    mode=sys.argv[3]
    result={"heads":fit,"actions":commit}[mode](Path(sys.argv[1]))
    for suffix,rec in (("",result),("_time",elapsed(start_time,cpu))):
        with (Path(sys.argv[2])/("adjacent_"+mode+suffix+".json")).open("xb") as f:
            f.write(encode(rec))
