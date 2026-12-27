"""A host-side live SDK observer with hidden shadow choices and immediate readout updates."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import asyncio
import json
import sys
from time import perf_counter_ns as clock
import numpy as np

from massive_capture import PANEL,TEXT
from massive_cell import respond
from massive_data import KEYS,N,checked,dataset,unpack
from massive_graph import e5
from massive_hooks import watch
from massive_live import live
from massive_panel import body,digest,require
from massive_prior import SECOND,matrix
from massive_session import adapter,environment
from massive_updates import Local


def fixed(folder,split):
    task,bank = dataset(folder,split)
    x = matrix(e5(folder,split)[:N])
    meta = checked(folder/"massive_v.json",SECOND)
    raw = unpack(folder,"massive_v_features",meta["streams"]["features"],(2260,63),"i1",split)
    codes = raw[-60:].astype(float)
    p = np.vstack([(codes/(4*np.linalg.norm(codes,axis=1)[:,None])).T,np.zeros(60)])
    # Frozen prior from the earlier development-only scoring run, not online cold start.
    learner = Local(x,task.owner,2*p,64)
    return task,bank,learner


def streams(task):
    queues = [np.flatnonzero(task.peer[:N]==j).tolist() for j in range(4)]
    require([len(q) for q in queues]==[178]*4,"peer queues")
    return list(zip(*queues,strict=True))


def shadow(state,rows):
    query = state.x[list(rows)]
    score = query@state.leaf.fit.w
    first = query@state.route.fit.w
    return list(zip(respond(score,state.owner).tolist(),respond(score,state.owner,first).tolist(),strict=True))


async def observe(f,groups,text,policy):
    tools = environment(f,groups)
    agent = f.actor(adapter(f,policy),tools)
    hook = watch(agent,tools.tools[0],groups)
    result = await f.Runner.run(agent,text,run_config=f.OFFLINE,max_turns=3,hooks=hook)
    service,action = hook.finish(result)
    require(tools.history==[dict(service=service,menu=groups[service])],"independent trace")
    return service,action


async def pipeline(f,task,cap,learner,who,texts,policy):
    trace = sha256()
    elapsed = Counter()
    # Each round starts four independent SDK invocations against a shared pre-round readout.
    # Inference is synchronous on the single GPU. No parallel kernel speedup is claimed.
    pending = 0
    peak = 0
    sequence = []
    status = Counter()
    scores = np.zeros((4,2),dtype=int)
    edits = [0,0]
    errors = np.zeros(4)
    async def example(i,guess):
        nonlocal pending,peak,errors
        turn = learner.begin(who,i)
        try:
            pending+=1
            peak = max(peak,pending)
            service,intent = await observe(f,task.groups,texts[i],policy)
            time = clock()
            require(intent==cap.choices[i,1] and task.owner[intent]==service,"uncached action")
            label = task.action[i]
            yes = bool(intent==label)
            front = bool(task.owner[label]==service)
            scores[task.peer[i]]+=np.array(guess)==label
            elapsed["judge"]+=clock()-time
            time = clock()
            kind,r,a = learner.deliver(turn,service,intent,route_ok=front,complete=yes)
            elapsed["update"]+=clock()-time
            sequence.append(i)
            status[kind]+=1
            edits[0]+=r
            edits[1]+=a
            trace.update(body([i,*guess,service,intent,front,yes,kind,r,a])+b"\n")
            if r or a:
                time = clock()
                errors = np.maximum(errors,learner.verify())
                elapsed["refit"]+=clock()-time
        finally:
            pending-=1
            learner.cancel(turn)
    started = clock()
    for rows in streams(task):
        t = clock()
        proposals = shadow(learner,rows)
        elapsed["shadow"]+=clock()-t
        await asyncio.gather(*(example(i,g) for i,g in zip(rows,proposals,strict=True)))
        require(pending==0 and not learner.pending,"settled")
    elapsed["outer"] = clock()-started
    require(peak==4 and sorted(sequence)==list(range(N)),"concurrency")
    return dict(source=who,peak=peak,order=sequence,hits=scores.tolist(),elapsed=dict(elapsed),
                status=dict(status),edits=edits,errors=errors.tolist(),events=trace.hexdigest())


def rollback(learner):
    out = []
    for who in (2,1,4):
        stale = learner.begin(who,0)
        t = clock()
        deleted = learner.revoke(who)
        dt = clock()-t
        errors = learner.verify()
        require(stale not in learner.pending,"cancelled")
        out.append([who,deleted,errors,dt])
    require(not learner.delivered and not learner.active and
            not learner.route.bits.any() and not learner.leaf.bits.any(),"withdrawn")
    return out


async def run(folder,home):
    from desk_capture import load_bank
    from open_teacher import import_fixture
    f = import_fixture()
    task,bank,learner = fixed(folder,False)
    texts = checked(folder/"local_text93.json",TEXT)
    results = []
    for j,k in enumerate(KEYS):
        root = home/("m80" if k=="m" else k)
        lib = home/("biased.so" if k=="m" else "implementation/engine.so")
        model,device,_,pin = load_bank(k,str(root))
        cap = bank[k]
        require(cap.record["source"]==pin,"checkpoint")
        learner.grant(1<<j,learn=True,steps=True)
        with device(str(lib),model.shape,model) as engine:
            policy,counts = live(model,engine,task,cap.domain[:N],cap.action[:N])
            r = await pipeline(f,task,cap,learner,1<<j,texts,policy)
            require(counts[0]==N and counts[1]+counts[2]==N,"calls")
            r["forwards"] = counts
            results.append(r)
            print(k,counts,r["status"],r["edits"],r["peak"],r["elapsed"],flush=True)
            del policy
        del engine,model
    masks = [digest([l.bits.tolist(),l.target.tolist()]) for l in (learner.route,learner.leaf)]
    return dict(panel=PANEL,prior=SECOND,results=results,states=masks,revoked=rollback(learner))


if __name__=="__main__":
    root = Path(sys.argv[1])
    data = body(asyncio.run(run(root,root.parent)))+b"\n"
    with (root/"massive_online.json").open("xb") as f:
        f.write(data)
    print("massive_online.json",len(data),sha256(data).hexdigest(),flush=True)
