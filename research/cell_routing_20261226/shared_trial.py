"""Separate actor interpreters, restart checks, cost accounting and interruption."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys

import torch

import shared_tokens as h
from carry_host import digest, require


def write(p,x):
    with p.open("x") as f:
        print(h.B.canonical(x),file=f)


def read(p):
    return json.loads(p.read_bytes())


def op(mode,j):
    return f"{mode}.{j:02}"


def run_phase(out,phase,mode):
    db = h.BudgetOwner(out/"budget.db")
    for name,seed,prompt in h.cases():
        generator = h.Generator(mode,seed,prompt)
        binding = h.binding(mode,seed,prompt)
        stem = out/(name+"."+mode)
        snapshot = Path(str(stem)+".pt")
        events = []
        if phase == "first":
            current = db.register(name,mode,binding,generator.seal(),h.allowed(mode))
            ticks = range(8)
        else:
            prior = generator.recover(snapshot)
            require((prior.run_id,prior.process_id,prior.epoch,prior.revision) ==
                    (name,mode,0,8), "snapshot binding")
            current = db.restore(prior,binding)
            require((current.epoch,current.revision,current.state_digest) ==
                    (1,8,prior.state_digest), "epoch")
            h.rejected(db.restore,prior,binding)
            h.rejected(db.admit,prior,op(mode,8),"BASE",h.cost(mode,8,1))
            ticks = range(8,16)
        for j in ticks:
            t,values,action,cost = generator.issue()
            require(t==j and generator.seal()==current.state_digest, "frontier")
            if t in (1,8):
                h.rejected(db.admit,current,op(mode,0),action,cost)
            ticket = db.admit(current,op(mode,j),action,cost)
            event = generator.step()
            require(event["measured"]==asdict(ticket.cost), "paid step")
            status = "stopped" if j==15 else "succeeded"
            current = db.complete(ticket,event["state"],status)
            events.append(event)
        if phase=="first":
            generator.save(snapshot,current)
        else:
            generator.finish()
            h.rejected(db.restore,current,binding)
            h.rejected(db.admit,current,"extra."+mode,"BASE",h.B.Cost())
        write(Path(str(stem)+"."+phase+".json"),events)


def interrupt(out):
    db = h.BudgetOwner(out/"budget.db")
    _,seed,prompt = next(h.cases())
    model = h.Generator("plain",seed,prompt)
    start = h.B.Frontier(**read(out/"prior.json"))
    require(model.seal() == start.state_digest, "crash setup")
    db.admit(start,"one","BASE",h.cost("plain",0,len(prompt)))
    event = model.step()
    print(h.B.canonical({"actual":event["measured"],"logits":event["logits"]}),flush=True)
    os._exit(86)


def worker(args,phase,mode):
    return subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),
                           *args,phase,mode],check=False,stdout=subprocess.PIPE,
                          text=True,timeout=300)


def failure(out,args,db,reference):
    name,seed,prompt = next(h.cases())
    binding = h.binding("plain",seed,prompt)
    g = h.Generator("plain",seed,prompt)
    cost = h.cost("plain",0,len(prompt))
    db.create_run("small",h.B.Cost(cost.dense_macs,cost.neural_calls,1,0),
                  h.objective(prompt),2)
    f = db.register("small","plain",binding,g.seal(),h.allowed("plain"))
    before = db.inspect("small")
    h.rejected(db.admit,f,"one","BASE",cost)
    require(db.inspect("small")==before and g.meter.calls==0, "byte gate")
    db.create_run("interrupted",h.limits(prompt),h.objective(prompt),40)
    f = db.register("interrupted","plain",binding,g.seal(),h.allowed("plain"))
    write(out/"prior.json",asdict(f))
    proc = worker(args,"interrupt","plain")
    require(proc.returncode==86, "crash did not reach post-forward state")
    check = json.loads(proc.stdout)
    require(check["logits"]==reference[name,"plain"][0]["logits"] and
            check["actual"]==asdict(cost), "observed attempted forward")
    new = h.BudgetOwner(out/"budget.db")
    view = new.inspect("interrupted")
    p, = view["processes"]
    ticket, = view["operations"]
    require(p["status"]==ticket["outcome"]=="pending" and p["revision"]==1 and
            ticket["result_digest"] is None and view["run"]["used_operations"]==1,
            "unacknowledged")
    require(view["run"]["remaining"] == asdict(h.limits(prompt).subtract(cost)), "retained")
    pending = h.B.Frontier(**ticket["ticket"]["frontier"])
    for front in (f,pending):
        h.rejected(new.restore,front,binding)
        h.rejected(new.admit,front,"repeat","BASE",cost)
    require(new.inspect("interrupted")==view, "no replay")
    return dict(exit=proc.returncode,pending=1,committed=0,rejected_after_exit=4,
                reserved=asdict(cost),observed=check,short_output_refused=True)


def verify_run(db, name, seed, prompt, path, reference):
    view = db.inspect(name)
    limits = h.limits(prompt)
    require(view["run"]["initial"] == asdict(limits) and
            view["run"]["used_operations"]==32 and len(view["operations"])==32
            and len(view["processes"])==2, "coverage")
    require(all((p["epoch"],p["revision"],p["status"]) == (1,16,"stopped")
                for p in view["processes"]), "terminal status")
    require(Counter(row["kind"] for row in view["events"]) ==
            Counter(create_run=1, register=2, admit=32, complete=32, restore=2), "log")
    nominal = asdict(limits)
    left = dict(nominal)
    operations = {r["operation_id"]:r for r in view["operations"]}
    order = []
    for e in view["events"]:
        if e["kind"]!="admit":
            continue
        tick = e["payload"]
        oid = tick["operation_id"]
        paid = operations[oid]
        mode = paid["process_id"]
        j = tick["frontier"]["revision"]-1
        result = reference[name,mode][j]
        require(tick==paid["ticket"] and oid==op(mode,j) and tick["cost"]==result["measured"]
                and result["state"]==paid["result_digest"] and tick["frontier"]["epoch"]==j//8
                and paid["outcome"]==("stopped" if j==15 else "succeeded"), "ticket")
        order.append(oid)
        for axis,spent in tick["cost"].items():
            nominal[axis] -= spent
            left[axis] = h.native(left[axis],spent,0,0,0)
            require(left[axis] == nominal[axis] >= 0, "native reservation replay")
    require(len(set(order))==32 and left==view["run"]["remaining"]==asdict(h.B.Cost()), "run balance")
    lanes = {}
    for mode in h.MODES:
        observed = []
        for phase in ("first","second"):
            observed += read(path/(name+"."+mode+"."+phase+".json"))
        expected = reference[name,mode]
        require(expected == observed, "post-restart diverged")
        lanes[mode] = {"before":h.B.digest_json(expected[:8]), "after":h.B.digest_json(expected[8:]),
                       "bytes":h.B.digest_json([v["byte"] for v in observed]),
                       "final":observed[-1]["state"], "left":[v["remaining"] for v in observed]}
    return dict(seed=seed,prompt_count=len(prompt),initial=asdict(limits),remaining=left,
                order=order,lanes=lanes,ledger=h.B.digest_json(view),events=len(view["events"]))


def run(out,args):
    out.mkdir(mode=0o700)
    db = h.BudgetOwner.create(out/"budget.db")
    reference = {}
    for name,seed,prompt in h.cases():
        db.create_run(name,h.limits(prompt),h.objective(prompt),40)
        for mode in h.MODES:
            gen = h.Generator(mode,seed,prompt)
            reference[name,mode] = [gen.step() for _ in range(16)]
            gen.finish()
    print("uninterrupted",len(reference)*16,flush=True)
    for phase in ("first","second"):
        with ThreadPoolExecutor(max_workers=2) as executor:
            operations = [executor.submit(worker,args,phase,mode) for mode in h.MODES]
            for act in operations:
                result = act.result()
                require(result.returncode==0 and not result.stdout.strip(), "worker status")
        for name,_,prompt in h.cases():
            view = db.inspect(name)
            count = 16 if phase=="first" else 32
            require(view["run"]["used_operations"]==count and len(view["processes"])==2,
                    "both workers")
        print("completed",phase,flush=True)
    runs = {name:verify_run(db,name,seed,prompt,out,reference) for name,seed,prompt in h.cases()}
    require(len(runs)==6, "runs")
    crash = failure(out,args,db,reference)
    here = Path(__file__).resolve().parent
    result = dict(main=h.MAIN,plan=h.PLAN,service=h.IMAGE,freeze=h.FREEZE,owner=h.OWNER,
                  torch=str(torch.__version__),python=sys.version.split()[0],runs=runs,crash=crash,
                  scripts={f:digest(here/f) for f in ("shared_tokens.py","shared_trial.py","carry_host.py")},
                  training=False,semantic_scoring=False,real_consumption=False,settlement=False)
    write(out/"shared_result.json",result)


if __name__ == "__main__":
    args = [str(Path(x).resolve()) for x in sys.argv[1:5]]
    repo,private,elf,out = map(Path,args)
    h.setup(repo,private,elf)
    with torch.inference_mode():
        if len(sys.argv)==5:
            run(out,args)
        elif sys.argv[5]=="interrupt":
            interrupt(out)
        else:
            run_phase(out,*sys.argv[5:])
