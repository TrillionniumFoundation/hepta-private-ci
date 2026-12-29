"""Exactly one local durable transaction per HCSN controller step, including its output."""
import dataclasses as dc
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import sys

import torch

from durable_state_v1 import budget_types as B
from durable_state_v1.durable_owner import DurableOwner
from durable_state_v1.qualification_helpers import CrashBeforeCommit

import shared_tokens as h

PLAN="ad30dbe82865eb07d5dd5f84287b3d2f42e080ad"
OWNER="061c067e410add429f9757a20eb596a606d8d28f"
HERE=Path(__file__).resolve().parent
FREEZE="0c42ccc620e3146ee9ae16e51ce0b7dd426ec458c906d4888ac08d2cf57e7d2c"
FILES=("__init__.py","budget_types.py","shared_budget.py","durable_owner.py","qualification_helpers.py")
R,P="run","worker"


def require(x,why):
    if not x:
        raise ValueError(why)


def denied(fn,*args):
    try:
        fn(*args)
    except B.BudgetError:
        return
    raise ValueError("unexpected success")


def sources():
    root=HERE/"durable_state_v1"
    raw=(root/"SOURCE_FREEZE.json").read_bytes()
    require(sha256(raw).hexdigest()==FREEZE,"manifest")
    files=json.loads(raw)["files"]
    for name in FILES:
        b=(root/name).read_bytes()
        require(len(b)==files[name]["bytes"] and sha256(b).hexdigest()==files[name]["sha256"],name)


def write(path,x):
    with path.open("x") as f:
        print(B.canonical(x),file=f)


def bind(mode,seed,prompt):
    base=dc.asdict(h.binding(mode,seed,prompt))
    base["resource_profile_digest"]=B.digest_json([PLAN,FREEZE,base["resource_profile_digest"]])
    return B.Binding(**base)


def prices(mode,prompt):
    return [dc.asdict(h.cost(mode,t,len(prompt) if not t else 1)) for t in range(h.STEPS)]


def add(parts):
    return {k:sum(p[k] for p in parts) for k in parts[0]}


def operation(i):
    return f"next-{i:02}"


def snapshot(g):
    raw=BytesIO()
    obj=dict(control={f.name:getattr(g.state,f.name) for f in dc.fields(g.state)},emitted=g.emitted,
             phase=len(g.emitted),version=1,policy=g.mode)
    torch.save(obj,raw)
    return raw.getvalue()


def restore(g,saved):
    obj=torch.load(BytesIO(saved["payload"]),weights_only=True,map_location="cpu")
    cursor=saved["frontier"]
    require(cursor.epoch==1 and cursor.revision==obj["phase"]==h.HALF and
            obj["version"]==1 and obj["policy"]==g.mode,"version")
    control=obj["control"]
    require(set(control)=={f.name for f in dc.fields(g.state)},"fields")
    g.state=h.ct.ControlState(**control)
    g.emitted=obj["emitted"]
    require(len(g.emitted)==h.HALF and all(type(x) is int and 0<=x<=255 for x in g.emitted),"bytes")
    require(g.state.future_inputs==h.STEPS-h.HALF and g.state.remaining==sum(
        sum(h.charges(g.mode,i,1)) for i in range(h.HALF,h.STEPS)),"remaining")
    require((g.state.memory is None)==(g.mode=="plain"),"memory")
    if g.state.memory is not None:
        g.model.memory_model=g.model.memory_factory()
    require(cursor.state_digest==g.seal(),"state and immutable weights")
    return cursor


def consume(db,i,binding,expected):
    op=operation(i)
    first=db.read_committed(R,op,binding)
    again=db.read_committed(R,op,binding)
    require(first==again and not first["acknowledged"] and first["emission"]==bytes([expected]),"delivery")
    old=db.storage_receipt(R)
    require(old["unacknowledged_emission_bytes"]==1,"one unacknowledged byte")
    denied(db.acknowledge,R,op,binding,"0"*64)
    require(db.acknowledge(R,op,binding,first["emission_digest"]),"ack")
    require(not db.acknowledge(R,op,binding,first["emission_digest"]),"duplicate")
    new=db.storage_receipt(R)
    require(new["unacknowledged_emission_bytes"]==0 and
            old["retained_bytes"]==new["retained_bytes"]+1,"outbox")
    receipt=db.read_committed(R,op,binding)
    require(receipt["emission"] is None and receipt["acknowledged"],"consumed")
    return first["state_digest"]


def advance(db,cursor,g,binding,first,end,cut=False,rollback=False):
    rows=[]
    for i in range(first,end):
        t,values,action,estimated=g.issue()
        require(t==i and cursor.revision==i and cursor.state_digest==g.seal(),"before")
        ticket=db.admit(cursor,operation(i),action,B.Cost(**dc.asdict(estimated)))
        row=g.step()
        raw=snapshot(g)
        if rollback and i==h.HALF-1:
            db=CrashBeforeCommit(db.path)
        cursor=db.complete_state(ticket,g.seal(),raw,bytes([row["byte"]]))
        require(cursor.revision==i+1 and cursor.state_digest==row["state"],"commit")
        if not (cut and i==h.HALF-1):
            require(consume(db,i,binding,row["byte"])==g.seal(),"delivery state")
        rows.append(row)
    return rows


def identity(name,mode):
    return name+"-"+mode


def start(folder,name,seed,prompt,mode,rollback):
    g=h.Generator(mode,seed,prompt)
    binding=bind(mode,seed,prompt)
    db=DurableOwner.create(folder/(name+".db"))
    db.create_run(R,B.Cost(**add(prices(mode,prompt))),binding.objective_digest,h.STEPS)
    cursor=db.register_state(R,P,binding,g.seal(),snapshot(g),h.allowed(mode))
    rows=advance(db,cursor,g,binding,0,h.HALF,True,rollback)
    require(db.storage_receipt(R)["unacknowledged_emission_bytes"]==1,"not pending")
    return rows


def reconnect(folder,name,seed,prompt,mode):
    db=DurableOwner(folder/(name+".db"))
    g=h.Generator(mode,seed,prompt)
    binding=bind(mode,seed,prompt)
    bad=dc.replace(binding,model_generation="0"*64)
    denied(db.restore_state,R,P,bad)
    denied(db.read_committed,R,operation(h.HALF-1),bad)
    resumed=db.restore_state(R,P,binding)
    cursor=restore(g,resumed)
    t,_,action,cost=g.issue()
    denied(db.admit,dc.replace(cursor,epoch=0),operation(t),action,B.Cost(**dc.asdict(cost)))
    require(consume(db,t-1,binding,g.emitted[-1])==cursor.state_digest,"delayed emission")
    rest=advance(db,cursor,g,binding,t,h.STEPS)
    g.finish()
    info=db.inspect(R)
    details=info["run"]
    require(details["used_operations"]==h.STEPS and not any(details["remaining"].values()),"ledger")
    store=db.storage_receipt(R)
    require(store["snapshot_bytes"]==store["retained_bytes"]>0 and
            store["unacknowledged_emission_bytes"]==0,"storage")
    projection=db.reservation_projection(R)
    require([m["reserved_cost"] for m in projection]==prices(mode,prompt) and
            all(m["outcome"]=="succeeded" for m in projection),"charges")
    return dict(rows=rest,projection=projection,stored=store["snapshot_bytes"],
                boundary=cursor.state_digest,version=[cursor.epoch,cursor.revision])


def interrupted(folder,name,seed,prompt,mode):
    db=DurableOwner(folder/(name+".db"))
    binding=bind(mode,seed,prompt)
    info=db.inspect(R)
    op=operation(h.HALF-1)
    table=info["operations"]
    require(len(table)==h.HALF and table[-1]["outcome"]=="pending" and
            all(u["outcome"]=="succeeded" for u in table[:-1]),"uncommitted")
    ticket=B.ticket_from_mapping(table[-1]["ticket"])
    require(ticket.operation_id==op,"operation")
    denied(db.restore_state,R,P,binding)
    denied(db.read_committed,R,op,binding)
    old=dc.replace(ticket.frontier,revision=h.HALF-1)
    denied(db.admit,old,op,ticket.action,ticket.cost)
    denied(db.admit,ticket.frontier,"retry",ticket.action,ticket.cost)
    db.fail_pending(ticket)
    denied(db.fail_pending,ticket)
    denied(db.restore_state,R,P,binding)
    denied(db.read_committed,R,op,binding)
    final=db.inspect(R)
    paid=prices(mode,prompt)
    require(final["run"]==info["run"] and final["run"]["used_operations"]==h.HALF and
            final["run"]["remaining"]==add(paid[h.HALF:]),"failed costs")
    require(final["processes"][0]["status"]==final["operations"][-1]["outcome"]=="failed" and
            final["operations"][-2]["result_digest"]==ticket.frontier.state_digest and
            db.storage_receipt(R)["unacknowledged_emission_bytes"]==0,"rollback")
    return dict(committed=h.HALF-1,admitted=h.HALF,retained_charge=add(paid[:h.HALF]),
                last=ticket.frontier.state_digest,phase="failed")


def run(phase,repo,private,elf,folder):
    sources()
    h.setup(repo,private,elf)
    results={}
    for case,seed,prompt in h.cases():
        for mode in h.MODES:
            key=identity(case,mode)
            if phase=="reference":
                g=h.Generator(mode,seed,prompt)
                rows=[g.step() for _ in range(h.STEPS)]
                g.finish()
                results[key]=dict(rows=rows,seed=seed,mode=mode,prompt_bytes=len(prompt))
            elif phase=="cut":
                results[key]=start(folder,key,seed,prompt,mode,False)
            elif phase=="resume":
                results[key]=reconnect(folder,key,seed,prompt,mode)
            elif phase=="rollback-"+mode:
                start(folder,"failure-"+mode,seed,prompt,mode,True)
                raise ValueError("expected process exit")
            elif phase=="failure-review":
                results[mode]=interrupted(folder,"failure-"+mode,seed,prompt,mode)
        if phase=="failure-review":
            break
    require(results,"empty")
    write(folder/(phase+".json"),results)
    if phase=="cut":
        os._exit(43)


if __name__=="__main__":
    run(sys.argv[1],*map(Path,sys.argv[2:]))
