"""One actor per process and block, ABBA/BAAB. Reuse every old PMF as a check."""
from collections import defaultdict
import gzip
import json
import math
from pathlib import Path
import subprocess
import sys
from time import process_time_ns as cpu,monotonic_ns as wall

from nine_cost import ACTORS,LAWS,SPLITS,check,wire,pin,ANCHOR,BLOCK,PICKS,flow,original


def schedule(j):
    a,b = ACTORS
    return (b,a,a,b) if j%2 else (a,b,b,a)


def once(study,world,label):
    s = study.s
    c = s.counts
    role = label.removesuffix("_side")
    cn,wn = (role+"_full_Actor_predict_"+x+"_ns" for x in ("CPU","wall"))
    times = {}

    def measured(actor,public,state,mask,key):
        check(actor==label and (actor,key) not in times,"scope")
        before = c[cn],c[wn]
        tick,ns = cpu(),wall()
        action = study.choose(actor,public,state,mask,key)
        cost = cpu()-tick,wall()-ns
        t = c[cn]-before[0],c[wn]-before[1],*cost
        check(all(v>=0 for v in t),"negative time")
        times[label,key] = t
        return action

    study.seen += 1
    w = s.m.policy_flow.ReachableOriginalPolicy(world,s.api,s.actors["e6"],study.evaluation,
                                                measured,c,study.budget)
    outcome = {law:w.evaluate(law,label) for law in LAWS}
    check(len(s.callback.take())==len(w.actions) and set(w.actions)==set(times),"count")
    costs = {"enumerated":[len(times),*map(sum,zip(*times.values(),strict=True))]}
    for law in LAWS:
        costs[law] = flow(w,label,law,times,outcome[law]["calls"])
    return {k:s.domain.distribution_wire(p) for k,p in outcome.items()},costs


def worker(root,old,bid,label):
    check(label in ACTORS and bid in PICKS,"worker")
    tape,_,revision = original.bind(root,old,ANCHOR)
    f,m = original.names(old,bid)
    meta = json.loads(m.read_bytes())
    check(meta["index"]==bid and meta["anchor"]==ANCHOR,"block")
    raw = original.checked(f,meta["data"])
    prior = gzip.decompress(raw).splitlines()
    check(len(prior)==2*BLOCK,"pairs")
    study = original.fixed(root)
    study.menu = (label,)
    parts = defaultdict(list)
    for j,line in enumerate(prior):
        i = bid*BLOCK+j//2
        split = SPLITS[j%2]
        world = original.propose(study,tape,original.NS,i,j%2)
        ident = original.sha256(study.s.api.signature(world).encode()).hexdigest()
        output,costs = once(study,world,label)
        b = json.loads(line)
        check(b["index"]==i and b["split"]==split and b["signature"]==ident and
              b["public"]==pin(wire(world)),"identical world")
        check(wire(output)==wire({law:b["laws"][law][label] for law in LAWS}),"identical PMF")
        for k,v in costs.items():
            parts[split,k,label].append(v)
    check(study.s.counts["original_rng_choice_calls"]==12*BLOCK,"sampler")
    a = study.report()
    totals = [[*k,*map(math.fsum,zip(*v,strict=True))] for k,v in sorted(parts.items())]
    check(sum(r[3] for r in totals if r[1]=="enumerated")==a["forwards"],"coverage")
    return dict(revision=revision,index=bid,label=label,data=meta["data"],
                totals=totals,forwards=a["forwards"],pmfs=a["pmfs"])


def run(root,old,plan):
    check(len(plan)==40 and all(c in "0123456789abcdef" for c in plan),"plan")
    rows = []
    path = Path(__file__).resolve()
    for j,bid in enumerate(PICKS):
        for label in schedule(j):
            record = json.loads(subprocess.check_output(
                [sys.executable,"-B",path,"worker",root,old,str(bid),label]))
            check(record["index"]==bid and record["label"]==label,"dispatch")
            rows.append(record)
            print(len(rows),bid,label,record["forwards"],flush=True)
    return dict(anchor=ANCHOR,plan=plan,measure=pin(path.read_bytes()),
                blocks=PICKS,rows=rows,active=False,settlement=False)


if __name__=="__main__":
    if sys.argv[1]=="worker":
        _,_,r,s,b,a = sys.argv
        sys.stdout.buffer.write(wire(worker(Path(r),Path(s),int(b),a)))
    else:
        _,r,s,out,plan = sys.argv
        original.retain(Path(out),wire(run(Path(r),Path(s),plan)))
