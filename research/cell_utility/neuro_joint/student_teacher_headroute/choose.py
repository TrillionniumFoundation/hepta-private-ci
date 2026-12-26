"""Order and billing rules. No task outcomes or future teacher choices enter model selection."""
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_headorder import choose as old
from ..student_teacher_headcodec import codec

f,c,s,z,check=old.f,old.c,old.s,old.z,old.check
HERE=Path(__file__).parent
STATES=850
TRIALS=64
ARMS=("random","balanced")
METHODS=("pooled","equal","slots","route")
FILES=("PLAN.md","__init__.py","choose.py","score.py","test_choose.py",
       "../student_teacher_headorder/choose.py","../student_teacher_headcodec/codec.py",
       "../student_teacher_headfusion/selection.json","../student_teacher_headfusion/score.json")


def files():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def assign(counts,order,balanced):
    check(len(counts)==24 and min(counts)>0 and sum(counts)==72)
    check(sorted(order)==list(range(24)))
    load=[0]*4
    n=[0]*4
    groups=[-1]*24
    priority=sorted(order,key=lambda i:-counts[i]) if balanced else order
    for j,i in enumerate(priority):
        group=j//6
        if balanced:
            group=min((g for g in range(4) if n[g]<6),key=lambda g:(load[g],n[g],g))
        groups[i]=group
        n[group]+=1
        load[group]+=int(counts[i])
    check(n==[6]*4)
    return groups,load


def sample(seed,counts):
    data=[]
    for i in range(TRIALS):
        def perm(tag,n):
            r=random.Random(seed+b"/headroute-v1/"+str(i).encode()+b"/"+tag)
            order=list(range(n))
            r.shuffle(order)
            return order
        shuffling=perm(b"groups",24)
        teachers=perm(b"teachers",3)
        order=perm(b"slots",72)
        data.append([(*assign(counts,shuffling,flag),teachers,order) for flag in (False,True)])
    return data


def inputs():
    text=(HERE/"seed.txt").read_text()
    seed=bytes.fromhex(text)
    check(len(seed)==32 and text==seed.hex()+"\n")
    return seed


def policy(endpoints,global_actions,fused):
    # Exact allowlist lookup. Empty strings represent missing/unauthorized/conflicting metadata.
    allowed=np.array([tag=="air" for tag in endpoints])
    check(fused.shape==global_actions.shape and fused.shape[-1]==len(endpoints))
    return np.where(allowed,fused,global_actions)


def quote(source,groups,stream,route):
    check(len(stream)==groups+216 and route[:groups].tolist()==list(range(groups)))
    previous=[None]*groups
    cold=steps=acks=0
    for i,item in enumerate(stream):
        who=route[i]
        body=item.tobytes()
        tag,packed=codec.encode(source,codec.ADAPT,previous[who],body)
        size=2*codec.w.HEADER.size+codec.cost((tag,packed))[0]
        if i<groups:
            cold+=size
        else:
            steps+=size
        previous[who]=body
        acks+=int(tag==codec.ACK)
    handshakes=groups*(1+codec.w.HEADER.size)
    return np.array([cold,steps,handshakes,cold+steps+handshakes,acks],dtype=np.int64)


def fit(lib,k,records,owners):
    ack,_,clocks=c.play(lib,"dense",k,records,owners)
    codes=ack["code"][:,5]
    check(np.isin(codes,[0,-2,-3]).all())
    return ack["q"][:,5],int((codes==-3).sum()),clocks


def prepare(repo):
    previous=json.loads((f.HERE/"selection.json").read_bytes())
    check(previous["files"]==f.files())
    _,workers,slots=s.t.dataset(repo)
    check(json.loads((s.HERE/"stream.json").read_bytes())["slots"]==s.t.root(slots))
    moments=np.array([[workers[owner].moments[j,index] for index in range(3)]
                       for j,owner in enumerate(slots)],dtype=np.int64)
    x,panels=f.project(repo)
    check(previous["public"]==z.hasharray(x) and previous["panels"]==panels)
    # Simulation fixture only. The deployed rule receives a declared service endpoint per request.
    endpoints=[""]*len(x)
    for name,(a,b) in panels.items():
        endpoints[a:b]=[name.split("/")[0]]*(b-a)
    check(set(endpoints)=={"air","line"})
    return moments,slots,x,endpoints


def replay(lib,moments,slots,x,endpoint,draw):
    groups,load,teachers,sequence=draw
    single,branch,route,counts=old.changes(moments,slots,groups,teachers,sequence)
    check(counts.tolist()==load)
    owners=np.zeros(len(single),dtype="u1")
    parent,p,clocks=fit(lib,1,single,owners)
    heads,b,local=fit(lib,4,branch,route)
    global_stats=single[0].astype(np.int64)
    stats=branch[:4].astype(np.int64)
    weights=heads[:4].astype(np.int64)
    check(np.array_equal(global_stats,stats.sum(axis=0)))
    models=[]
    for i,who in enumerate(route[4:],1):
        stats[who]+=branch[i+3]
        global_stats+=single[i]
        check(np.array_equal(global_stats,stats.sum(axis=0)))
        weights[who]=heads[i+3]
        models.append([parent[i],weights.sum(axis=0),counts@weights])
    check(np.array_equal(weights,heads[:4]) and np.array_equal(stats,branch[:4]))
    models=np.array(models,dtype=np.int64)
    acts=f.decide(x,models.reshape(-1,z.N)).reshape(216,3,len(x))
    selected=policy(endpoint,acts[:,0],acts[:,2])
    votes=np.concatenate([acts,selected[:,None]],axis=1)
    pricing=np.stack([quote(1,1,single,owners),quote(1,4,branch,route),quote(0,4,heads,route)])
    return votes,z.hasharray(models),pricing,[p,b],[clocks,local]


def run(repo,output):
    start=s.clock.now()
    moments,slots,x,endpoint=prepare(repo)
    counts=np.bincount(slots)[1:].tolist()
    draws=sample(inputs(),counts)
    init=s.clock.timing(start)
    tick=s.clock.now()
    model=sha256()
    votes=sha256()
    pricing=np.zeros((2,3,5),dtype=np.int64)
    fallback=np.zeros((2,2),dtype=np.int64)
    time=np.zeros((2,2,2),dtype=np.int64)
    loads=[[],[]]
    with TemporaryDirectory() as tmp,output.open("xb") as sink:
        lib,build=c.build(Path(tmp))
        compile_cost=s.clock.timing(tick)
        tick=s.clock.now()
        for pair in draws:
            last=None
            for j,spec in enumerate(pair):
                actions,signature,fees,codes,clocks=replay(lib,moments,slots,x,endpoint,spec)
                if last is not None:
                    check(np.array_equal(last,actions[:,0]))
                last=actions[:,0]
                pricing[j]+=fees
                fallback[j]+=codes
                time[j]+=clocks
                loads[j].append(sorted(spec[1]))
                model.update(bytes.fromhex(signature))
                raw=actions.tobytes()
                votes.update(raw)
                sink.write(raw)
    check(output.stat().st_size==TRIALS*2*216*4*STATES)
    report=dict(files=files(),build=build,root=s.t.root(draws),models=model.hexdigest(),actions=votes.hexdigest(),
                loads=loads,arms=ARMS,methods=METHODS,exact=fallback.tolist(),fees=pricing.tolist(),
                streams=("global","groups","heads"),fields=("initial","step","handshake","total","acks"))
    return report,dict(setup=init,compile=compile_cost,training_and_quote=s.clock.timing(tick),
                       paired_cpu_wall_ns=time.tolist(),total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
