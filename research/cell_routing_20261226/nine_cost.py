"""Two-order replay. The evaluator owns all truth and branch probabilities."""
from collections import defaultdict
from fractions import Fraction as Q
import gzip
import json
import math
from pathlib import Path
import sys
from time import monotonic_ns as wall,process_time_ns as cpu

import nine_single as original

ACTORS,LAWS,SPLITS = original.ACTORS,original.LAWS,original.SPLITS
check,wire,pin = original.check,original.wire,original.pin
PLAN = "b8e7c2e856e759f927c2392e175c232f5d6636ab"
ANCHOR = "f460d9a07a0430bc767cd07121ddb8699ffdae7db153190eeede903ad4b2eb64"
BLOCK = original.BLOCK
PICKS = (0,1,32,68,124,156,177,221,233,285,317,339,366,414,442,466,484,511)


def flow(w,label,law,observed,expected):
    # Collapse accumulated-fee paths only after evaluation. Fees are not
    # inputs of the decision or transition functions. Tick strictly grows.
    reach = {w.root:Q(1)}
    mass = {}
    ended = Q(0)
    for tick in range(7):
        future = defaultdict(Q)
        for k,p in reach.items():
            check(k not in mass and p>0 and w.states[k]["tick"]==tick,"reachable")
            mass[k] = p
            key = label,k
            a = w.actions[key]
            if a in (0,4,5):
                ended += p
            else:
                for prob,child,_ in w.edge_cache[law,k,a]:
                    future[child] += p*prob
        reach = future
        check(ended+sum(reach.values())==1,"mass")
    check(ended==1 and not reach,"terminal")
    calls = sum(mass.values())
    check(calls==expected,"joint PMF expectation")
    vals = [sum(m*observed[label,k][j] for k,m in mass.items()) for j in range(4)]
    return [float(v) for v in (calls,*vals)]


def once(study,public,order):
    times = {}
    s = study.s
    c = s.counts

    def measured(label,public,state,mask,key):
        role = label.removesuffix("_side")
        cn,wn = (role+"_full_Actor_predict_"+x+"_ns" for x in ("CPU","wall"))
        before = c[cn],c[wn]
        tick,ns = cpu(),wall()
        action = study.choose(label,public,state,mask,key)
        cost = (cpu()-tick,wall()-ns)
        t = (c[cn]-before[0],c[wn]-before[1],*cost)
        check((label,key) not in times and all(v>=0 for v in t),"duplicate or negative")
        times[label,key] = t
        return action

    study.seen += 1
    w = s.m.policy_flow.ReachableOriginalPolicy(public,s.api,s.actors["e6"],study.evaluation,
                                                measured,c,study.budget)
    result = {law:{label:w.evaluate(law,label) for label in order} for law in LAWS}
    check(len(s.callback.take())==len(w.actions) and set(w.actions)==set(times),"one action")
    records = {}
    for label in ACTORS:
        part = [v for (a,_),v in times.items() if a==label]
        records["enumerated",label] = [len(part),*map(sum,zip(*part,strict=True))]
        for law in LAWS:
            records[law,label] = flow(w,label,law,times,result[law][label]["calls"])
    return result,records


def probe(root,tape,idx,order,raw):
    study = original.fixed(root)
    parts = defaultdict(list)
    chunks = []
    for i in range(idx*BLOCK,(idx+1)*BLOCK):
        for j,split in enumerate(SPLITS):
            world = original.propose(study,tape,original.NS,i,j)
            ident = original.sha256(study.s.api.signature(world).encode()).hexdigest()
            result,records = once(study,world,order)
            for (law,label),values in records.items():
                parts[split,law,label].append(values)
            table = {law:{label:study.s.domain.distribution_wire(p) for label,p in group.items()}
                     for law,group in result.items()}
            chunks.append(wire(dict(index=i,split=split,public=pin(wire(world)),
                                    signature=ident,laws=table)))
    check(gzip.compress(b"".join(chunks),compresslevel=2,mtime=0)==raw,"changed PMFs")
    check(study.s.counts["original_rng_choice_calls"]==12*BLOCK,"frozen sampler")
    actual = study.report()
    total = []
    for key in sorted(parts):
        v = parts[key]
        check(len(v)==BLOCK,"panel")
        total.append([*key,*[math.fsum(column) for column in zip(*v,strict=True)]])
    check(sum(x[3] for x in total if x[1]=="enumerated")==actual["forwards"],"coverage")
    return total,actual["forwards"]


def run(root,old,output):
    tape,_,revision = original.bind(root,old,ANCHOR)
    rows = []
    path = Path(__file__)
    for i,idx in enumerate(PICKS):
        f,m = original.names(old,idx)
        meta = json.loads(m.read_bytes())
        check(meta["anchor"]==ANCHOR and meta["index"]==idx,"block")
        raw = original.checked(f,meta["data"])
        turns = (0,1) if i%2==0 else (1,0)
        for j in turns:
            order = ACTORS[::-1] if j else ACTORS
            v,n = probe(root,tape,idx,order,raw)
            check(meta["forwards"]==n,"forward count")
            row = dict(index=idx,reverse=bool(j),totals=v,forwards=n,data=pin(raw))
            rows.append(row)
            print(i,idx,j,n,flush=True)
    return dict(anchor=ANCHOR,revision=revision,plan=PLAN,measure=pin(path.read_bytes()),
                blocks=list(PICKS),rows=rows,active=False,settlement=False,
                columns=["split","law","label","calls","predict_cpu_ns","predict_wall_ns",
                         "callback_cpu_ns","callback_wall_ns"])


if __name__=="__main__":
    root,old,out = map(Path,sys.argv[1:])
    original.retain(out,wire(run(root,old,out)))
