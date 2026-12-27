"""Replay the observed completion order and check exact source support after each transition."""
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import sys
import numpy as np

from massive_cell import KEYS,N,SOURCES,respond
from massive_data import ROOT,checked
from massive_online import fixed,streams
from massive_panel import body,digest,require
from massive_prior import external
from massive_step import records,sponsors
from massive_updates import Local

PIN = "d3d362a1befcb196bb1e7e720f8e85cb3cb36e4b526584f07b134ac0370b37db"


def verify_store(state,log,mask):
    require(np.array_equal(state.leaf.bits,log.actions&mask) and
            np.array_equal(state.route.bits,log.prefixes&mask),"support set")
    p,a = sponsors(log,mask)
    require(np.array_equal(state.route.target[p],log.route[p]) and
            np.array_equal(state.leaf.target[a],log.target[a]),"assignments")
    return [len(p),len(a)]


def independent(task,x,prior,labels,mask):
    # Build predictions from an independent dual identity given a sparse index set.
    w = []
    for offset,table,codes,k,lam in [(np.zeros((64,18)),labels.prefixes,labels.route,18,4),
                                     (prior,labels.actions,labels.target,60,64)]:
        ix = np.flatnonzero(table&mask)
        z = x[ix]
        y = np.eye(k)[codes[ix]]
        u = np.linalg.solve(z@z.T+lam*np.eye(len(z)),y-z@offset)
        w.append(offset+z.T@u)
    return w


def recompute(task,log,learner,results):
    runs = []
    current = 0
    for who,r in zip(SOURCES,results,strict=True):
        j = who.bit_length()-1
        require(r["source"]==who and r["peak"]==4 and len(r["order"])==N,"run")
        learner.grant(who,learn=True,steps=True)
        transcript = sha256()
        stats = {}
        totals = np.zeros((4,2),dtype=int)
        edits = [0,0]
        single = 0
        top_error = 0.
        for batch,rows in enumerate(streams(task)):
            order = r["order"][4*batch:4*batch+4]
            require(sorted(order)==sorted(rows),"round")
            route,leaf = learner.route.fit,learner.leaf.fit
            inputs = learner.x[list(rows)]
            scores = inputs@leaf.w
            uniform = respond(scores,task.owner)
            strict = respond(scores,task.owner,inputs@route.w)
            for i in order:
                z = rows.index(i)
                guess = [int(uniform[z]),int(strict[z])]
                intent = int(log.proposed[i,j])
                service = int(task.owner[intent])
                single+=int(len(task.groups[service])==1)
                front = bool(log.prefixes[i]&who)
                yes = bool(log.actions[i]&who)
                kind = "complete" if yes else "prefix" if front else "reject"
                ar = int(front and not learner.route.bits[i])
                al = int(yes and not learner.leaf.bits[i])
                status = learner.deliver(learner.begin(who,i),service,intent,route_ok=front,complete=yes)
                require(status==(kind,ar,al),"event")
                transcript.update(body([i,*guess,service,intent,front,yes,kind,ar,al])+b"\n")
                totals[z]+=np.array(guess)==task.action[i]
                stats[kind] = stats.get(kind,0)+1
                edits[0]+=ar
                edits[1]+=al
                if ar or al:
                    top_error = max(top_error,max(learner.verify()))
        current|=who
        members = verify_store(learner,log,current)
        require(r["status"]==stats and r["hits"]==totals.tolist() and
                r["edits"]==edits and r["forwards"]==[0,0,0] and
                r["events"]==transcript.hexdigest() and max(r["errors"])<1e-8 and top_error<1e-8,
                "SDK consistency")
        require(set(r["elapsed"])=={"judge","update","refit","shadow","outer"} and
                min(r["elapsed"].values())>0 and
                r["elapsed"]["outer"]*2>=sum(r["elapsed"].values()),"accounting")
        runs.append(dict(teacher=KEYS[j],members=members,proposed=totals.sum(axis=0).tolist(),
                         calls=N,forwards=0,edits=edits,events=r["events"]))
    return runs


def withdraw(learner,log,record):
    require(record["states"]==[digest([r.bits.tolist(),r.target.tolist()]) for r in
                                (learner.route,learner.leaf)],"terminal support")
    active = 7
    steps = []
    for who,observed in zip((2,1,4),record["revoked"],strict=True):
        pending = learner.begin(who,0)
        result = learner.revoke(who)
        active^=who
        require(pending not in learner.pending and observed[:2]==[who,result] and
                max(observed[2])<1e-8 and observed[3]>0,"revocation")
        learner.verify()
        steps.append([active,verify_store(learner,log,active)])
    return steps


def all_orders(task,log,frozen):
    data = external(task)
    reference = {j:independent(task,frozen.x,2*data.p,log,j) for j in range(8)}
    states = {}
    count = 0
    for order in permutations(SOURCES):
        state = Local(frozen.x,task.owner,2*data.p,64)
        active = 0
        for sign,who in [(1,k) for k in order]+[(-1,k) for k in order]:
            if sign>0:
                state.grant(who,learn=True,steps=True)
                for i in range(N):
                    y = int(log.proposed[i,who.bit_length()-1])
                    event = state.begin(who,i)
                    status = state.deliver(event,int(task.owner[y]),y,route_ok=bool(log.prefixes[i]&who),
                                           complete=bool(log.actions[i]&who))
            else:
                state.revoke(who)
            active^=who
            state.verify()
            verify_store(state,log,active)
            domain,leaf = reference[active]
            require(max(np.max(np.abs(state.route.fit.w-domain)),np.max(np.abs(state.leaf.fit.w-leaf)))<1e-9,
                    "dual comparison")
            u = data.examples
            for mode in ("leaf","separate"):
                a = respond(u@state.leaf.fit.w,task.owner,u@state.route.fit.w if mode=="separate" else None)
                b = respond(u@leaf,task.owner,u@domain if mode=="separate" else None)
                require(np.array_equal(a,b),"prediction order")
                key = str(active)+"_"+mode
                hits = (a==data.y).reshape(-1,10).sum(axis=0).tolist()
                result = [sha256(a.astype(np.uint8).tobytes()).hexdigest(),hits]
                require(states.setdefault(key,result)==result,"path dependence")
                count+=len(a)
    require(len(states)==16,"all source masks")
    return dict(states=states,decisions=count,orders=6)


def evaluate(path):
    obs = checked(path,PIN)
    require(obs["control"]=="cached_actions","cache")
    task,bank,state = fixed(ROOT,True)
    log = records(task,bank)
    rows = recompute(task,log,state,obs["results"])
    after = withdraw(state,log,obs)
    return dict(runs=rows,after=after,comparison=all_orders(task,log,state))


if __name__=="__main__":
    sys.stdout.buffer.write(body(evaluate(Path(sys.argv[1])))+b"\n")
