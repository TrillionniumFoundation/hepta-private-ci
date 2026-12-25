"""Withdrawal replay comparisons against frozen Rust and a single-profile full replay."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from ..amplitude.signals import check
from ..cadence import stream
from ..native_edit import engine as en
from ..order_windows import order, worker, withdraw
from . import events, rpc, ticks

HERE=Path(__file__).parent
FILES=("PLAN.md","ticks.cpp","ticks.py","events.py","rpc.py","study.py",
       "../order_windows/results.json","../order_windows/order.py","../order_windows/withdraw.py",
       "../order_windows/worker.py","../cadence/stream.py","../adaptive/adaptive.rs",
       "../adaptive/compare.py","../native_edit/engine.cpp","../native_edit/engine.py")
TRIALS=("full","patch","shortcut")


@dataclass(frozen=True)
class Snapshot:
    data: events.Events
    graph: events.Graph
    cache: np.ndarray

    @property
    def storage(self):
        return self.data.storage+self.graph.storage+self.cache.nbytes


def replay(dll,before,anchor,method):
    start=en.mark()
    data,rows=before.data.remove(anchor)
    if method=="full":
        graph=events.initial(data)
        cache,counts=ticks.heat(dll,data.raw,data.lengths,graph.edges)
    else:
        graph=before.graph.remove(anchor)
        cache,counts=ticks.heat(dll,data.raw,data.lengths,graph.edges,before.graph.edges,
                                before.cache[rows].copy(),method)
    x=ticks.channels(data.raw,data.lengths,cache)
    elapsed=en.duration(start)
    return Snapshot(data,graph,cache),x,counts,elapsed


def costs(dll,before,anchor,expected_x,y,edges):
    logs={k:[] for k in TRIALS}
    saved=receipt=shortcut=stats=None
    for i in range(3):
        for k in TRIALS[i:]+TRIALS[:i]:
            state,x,counts,measured=replay(dll,before,anchor,k)
            logs[k].append(measured)
            check(np.array_equal(state.data.y,y) and np.array_equal(state.graph.edges,edges))
            if k!="shortcut":
                check(np.array_equal(x,expected_x))
                proof=rpc.stamp(state.graph,state.cache)
                if receipt is not None:
                    check(receipt==proof)
                receipt=proof
            if k=="patch":
                if saved is None:
                    saved,stats=state,counts
                check(counts==stats and np.array_equal(state.cache,saved.cache))
            if k=="shortcut" and shortcut is None:
                shortcut=x
            del x,state
    return saved,stats,{k:stream.summary(v) for k,v in logs.items()},shortcut,receipt


def cold(tick_lib,model_lib,snapshot,version,receiver,p,report,proof):
    start=en.mark()
    packet=rpc.send(snapshot.data,version)
    pack=en.duration(start)["wall_ms"]
    env=os.environ.copy()
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        env[key]="1"
    proc=subprocess.run([sys.executable,"-B","-m","neuro_joint.edge_replay.rpc",
                         tick_lib._name,model_lib._name],input=packet,stdout=subprocess.PIPE,
                        check=True,timeout=90.,env=env)
    chosen=receiver.accept(packet,proc.stdout,version,snapshot.data,proof,p,report)
    elapsed=en.duration(start)["wall_ms"]
    old=worker.HEADER.size+8*len(snapshot.data.sessions)+8*257*len(snapshot.data.raw)
    return chosen,dict(pack_ms=pack,complete_ms=elapsed,send=len(packet),reply=len(proc.stdout),
                       old_send=old,old_reply=worker.RECEIPT.size+385*8)


def init(tick_lib,binary,groups,roster):
    begin=en.mark()
    data=events.prepare(groups,roster[:81])
    graph=events.initial(data)
    cache,_=ticks.heat(tick_lib,data.raw,data.lengths,graph.edges)
    state=Snapshot(data,graph,cache)
    record=dict(build=en.duration(begin),bytes=state.storage,rows=len(data.y))
    x,y,_,source,_=order.inputs(binary,groups,roster[:81],roster[:15])
    check(np.array_equal(y,data.y) and np.array_equal(events.edges_array(source),graph.edges)
          and np.array_equal(ticks.channels(data.raw,data.lengths,cache),x))
    return state,record


def scenario(dll,model,binary,groups,roster,panels,reference):
    before,initial=init(dll,binary,groups,roster)
    receiver=rpc.Receiver()
    panel_graph=None
    records=[]
    for version,(live,anchors,anchor) in enumerate(withdraw.drop_rosters(roster),1):
        start=en.mark()
        x,y,_,source,_=order.inputs(binary,groups,live,anchors)
        rust_ms=en.duration(start)["wall_ms"]
        edges=events.edges_array(source)
        after,stats,timing,incorrect,proof=costs(dll,before,anchor,x,y,edges)
        changed=int(np.sum(edges!=before.graph.edges))
        before=after
        method=worker.rule(len(live))
        patched=ticks.channels(after.data.raw,after.data.lengths,after.cache)
        p,report,fit_ms=withdraw.fresh(model,patched,after.data.y,method)
        authority,req,full_ms=withdraw.fresh(model,x,y,method)
        check(np.max(np.abs(authority-p))<1e-7 and report==req)
        recovered,transport=cold(dll,model,after,version,receiver,p,report,proof)
        prior=reference["records"][version-1]
        check(prior["active"]==len(live) and prior["new_edges"]==changed and
              prior["bytes"]==transport["old_send"]*2+transport["old_reply"] and
              abs(prior["objective"]-report["objective"])<1e-6 and prior["reached"]==report["reached"])
        bad_rows=int(np.any(x[:,3]!=incorrect[:,3],axis=1).sum())
        invalid=int((np.count_nonzero(incorrect[:,3],axis=1)>12).sum())
        bad,_,bad_ms=withdraw.fresh(model,incorrect,y,method)
        del patched,incorrect,x
        if panel_graph!=source:
            views={tag:panel.features(binary,source) for tag,panel in panels.items()}
            panel_graph=source
        observations={}
        for tag,v in views.items():
            actions=order.predict(v,authority)
            check(np.array_equal(order.predict(v,p),actions) and np.array_equal(order.predict(v,recovered),actions))
            observations[tag]=dict(tested=len(actions),patch_flips=0,cold_flips=0,
                                   shortcut_flips=int((order.predict(v,bad)!=actions).sum()))
        records.append(dict(tasks=len(live),edges_changed=changed,rows=len(y),episodes=len(after.data.lengths),
                            persistent_bytes=after.storage,counts=stats,cost=timing,transport=transport,
                            rust_training_check_ms=rust_ms,fit_ms=fit_ms,reference_fit_ms=full_ms,
                            shortcut_fit_ms=bad_ms,wrong_rows=bad_rows,top_k_violations=invalid,
                            max_error=float(max(np.max(np.abs(q-authority)) for q in (p,recovered))),
                            same_training_channels=True,objective=report["objective"],reached=report["reached"],
                            actions=observations))
    return dict(first=initial,records=records,committed=receiver.committed)


def measure(archive,folder,binaries):
    start=en.mark()
    prior=json.loads((HERE/"../order_windows/results.json").read_bytes())
    binary=binaries/"adaptive"
    check(sha256(binary.read_bytes()).hexdigest()==prior["rust"])
    groups,airline=order.corpus(archive)
    rosters=order.orders(groups,airline)
    panels={tag:order.Panel(folder,tag,groups) for tag in ("o4","gpt")}
    runs={}
    with ticks.backend() as dll,stream.backend() as (model,build):
        for key in ("hash0","retail_first"):
            print("checking",key,file=sys.stderr,flush=True)
            runs[key]=scenario(dll,model,binary,groups,rosters[key],panels,prior["withdrawals"][key])
    records=[v for run in runs.values() for v in run["records"]]
    sums={m:{clock:sum(v["cost"][m][clock] for v in records) for clock in stream.CLOCKS}
          for m in TRIALS}
    totals={k:sum(v["transport"][k] for v in records) for k in records[0]["transport"]}
    return dict(scenarios=runs,timing=sums,transport=totals,
                rust=prior["rust"],cpu_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_peak_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                elapsed=en.duration(start),build=build,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(measure(*map(Path,sys.argv[1:])),allow_nan=False,sort_keys=True))
