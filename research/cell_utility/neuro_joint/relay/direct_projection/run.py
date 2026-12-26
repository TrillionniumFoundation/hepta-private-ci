"""Compare exact projected replies on fixed directions. No score selection or new target reads."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from ..direct_history.wire import acknowledge,pack,unpack
from ..direct_line.dyadic import prepare
from ..direct_schur.exact import P,encode,projected
from ..direct_schur.exchange import allocate,incoming
from ..direct_schur.project import audit,choose,install,replies,send_direction
from ..direct_shrink.schedule import credits,roster
from ..direct_stream.protocol import SCHEDULE
from ..direct_stream.reference import panels
from ..model import check
from .lock import HERE,bind
from .rectangles import METHODS,REPEATS,make,reference


def replay(root,rows,sources,state,order,seq,known):
    check(order.ledger[5],"locked nonempty wave")
    h,lex,up,_ = incoming(rows,order,seq,root,state,"diagonal")
    base = unpack(pack(h,8),P,8)
    v,direction = send_direction(lex,seq)
    assignment = roster(root)
    group = [sources[j] for j in assignment]
    checks = [reference(item,v) for item in group]
    exact = [projected(item,v) for item in group]
    center,radius,reply,_ = replies(exact,seq)
    candidates,decision,bounds,_ = choose(state,base,v,center,radius)
    models = {}
    for name,(b,a) in candidates.items():
        models[name],final = install(b,v,a,seq)
    ack = acknowledge(seq)
    check(up+direction+reply+final+ack+SCHEDULE==order.ledger[2],"frames")
    record = audit(state,group,exact,models,v,decision,bounds)
    check(record==known,"old exact audit")
    expected = dict(checks=checks,values=exact,packets=[encode(x) for x in exact[1:]],
                    models={k:w.astype("<f8").tobytes() for k,w in models.items()},decision=decision,
                    bounds=bounds,state=state.copy(),base=base,direction=v,assignment=assignment)
    return expected


def evaluate(method,rows,examples,calls,seq,rotation,audit_pass):
    timing,cost = Counter(),Counter()
    start = perf_counter_ns()
    owner = [make(method,a,y,calls) for a,y in rows]
    timing["prepare"] = perf_counter_ns()-start
    fingerprint = sha256()
    for index in range(8):
        root = (index+rotation)%8
        row = examples[root]
        v = row["direction"]
        items = [owner[j] for j in row["assignment"]]
        if method!="integer" and audit_pass:
            # Extra audit uses separate objects so counters and timings reflect measured work only.
            for j,target in zip(row["assignment"],row["checks"],strict=True):
                t,c,e = make(method,*rows[j],calls).products(v)
                u,b,s = target
                check([z<<s for z in t+c]==[z<<e for z in u+b],"products")
        begin = perf_counter_ns()
        values = [item.reduce(v) for item in items]
        reduced = perf_counter_ns()
        center,radius,_,encoded = replies(values,seq)
        received = perf_counter_ns()
        candidates,decision,bounds,solved = choose(row["state"],row["base"],v,center,radius)
        guarded = perf_counter_ns()
        models = {}
        for name,(b,a) in candidates.items():
            w,_ = install(b,v,a,seq)
            models[name] = w.astype("<f8").tobytes()
            acknowledge(seq)
        done = perf_counter_ns()
        packets = [encode(x) for x in values[1:]]
        check(values==row["values"] and packets==row["packets"],"all exact terms and packed replies")
        check(models==row["models"] and decision==row["decision"] and bounds==row["bounds"],
              "candidate, decision and enclosure")
        fingerprint.update(bytes([root]))
        fingerprint.update(b"".join(packets)+b"".join(models.values()))
        timing.update(reduce=reduced-begin,wire_encode=encoded-reduced,transfer=received-encoded,
                      solve=solved-received,guard=guarded-solved,install_all=done-guarded)
        if index==0:
            timing["single_reduce"] = reduced-begin
            timing["single"] = timing["prepare"]+reduced-begin
    for item in owner:
        cost.update(item.cost)
        timing.update(item.clock)
    cost["layout"] = sum(item.storage() for item in owner)
    timing["reuse"] = timing["prepare"]+timing["reduce"]
    if method in ("inline","c"):
        check(cost["forward"]==64 and cost["backward"]==64 and
              not cost["forward_fallback"] and not cost["backward_fallback"],"native coverage")
    return dict(cost),dict(timing),fingerprint.hexdigest()


def measure(rows,examples,calls,seq,index):
    clocks = {k:[] for k in METHODS}
    counts,digests = {},[]
    for trial in range(REPEATS+1):
        digest = None
        rotation = (index+seq+trial)%8 if trial else 0
        for pos in range(len(METHODS)):
            method = METHODS[(pos+index+seq+trial)%len(METHODS)]
            cost,timing,value = evaluate(method,rows,examples,calls,seq,rotation,trial==0)
            if digest is None:
                digest = value
            check(digest==value,"matched transcript")
            if trial==0:
                counts[method] = cost
            check(counts[method]==cost,"stable storage and calls")
            clocks[method].append(timing)
        digests.append(digest)
    check(counts["inline"]==counts["c"],"same native shapes")
    return dict(cost=counts,digests=digests),clocks


def panel(waves,old,calls,index):
    history = [[] for _ in range(8)]
    states = [np.zeros(P*(P+3)//2,"<i8") for _ in range(8)]
    actual,virtual = [0]*8,[0]*8
    seen = [[0]*8 for _ in range(8)]
    records,timing = [],[]
    for seq,blocks in enumerate(waves,1):
        start = perf_counter_ns()
        for i,(x,y,_) in enumerate(blocks):
            history[i].append((np.c_[np.ones(len(y)),x],y.astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
        inputs = [(a,b,None) for a,b in rows]
        orders = allocate(inputs,credits(blocks),seq,seen,actual,virtual,"natural")
        scheduled = perf_counter_ns()
        sources = [prepare(a,y) for a,y in rows]
        examples = []
        for root,order in enumerate(orders):
            prior = old["natural"][root]
            check(order.ledger==prior["ledger"][seq-1],"admission")
            actual[root],virtual[root] = order.ledger[3:5]
            seen[root] = [len(y) for a,y in rows]
            examples.append(replay(root,rows,sources,states[root],order,seq,prior["events"][seq-1]))
        checked = perf_counter_ns()
        result,times = measure(rows,examples,calls,seq,index)
        result["bills"] = [r.ledger[2] for r in orders]
        records.append(result)
        timing.append(dict(input_schedule=scheduled-start,reference=checked-scheduled,runs=times))
    return records,timing


def run(archive,*args):
    start = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,old,calls = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        streams = dict(panels(archive,prior))
        projected_time = perf_counter_ns()
        check(streams.keys()==old["panels"].keys() and len(streams)==12,"roster")
        results,times = {},{}
        for i,(k,waves) in enumerate(streams.items()):
            results[k],times[k] = panel(waves,old["panels"][k],calls,i)
    clock = dict(total=perf_counter_ns()-start,binding=bound-start,projection=projected_time-bound,
                 panels=times)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,repeats=REPEATS,panels=results)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
