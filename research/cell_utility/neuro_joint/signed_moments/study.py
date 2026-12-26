"""Compare withdrawal costs for signed moments and individually refitted gates."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

from threadpoolctl import threadpool_limits

from ..amplitude.signals import check
from ..cadence import stream
from ..edge_replay import events,ticks
from ..native_edit import engine as en
from ..order_windows import order,withdraw,worker
from . import comparison as c

HERE=Path(__file__).parent
FILES=("PLAN.md","matrix.py","comparison.py","study.py","../cadence/stream.py",
       "../edge_replay/ticks.py","../edge_replay/ticks.cpp","../edge_replay/events.py",
       "../edge_replay/results.json","../order_windows/order.py","../native_edit/engine.py",
       "../native_edit/engine.cpp","../adaptive/adaptive.rs")


def scenario(groups,roster,tick_lib,engine,binary,panels,earlier):
    before=prior_bp=old_source=None
    tables={}
    rounds=[]
    steps=[(roster[:81],roster[:15],None),*withdraw.drop_rosters(roster)]
    for idx,(live,anchors,drop) in enumerate(steps):
        batch,edit,setup=c.prepare(tick_lib,groups,roster,before,drop)
        check(len(batch.data.sessions)==len(live) and batch.data.anchors==len(anchors))
        source=events.edge_list(batch.graph.edges)
        check(source==order.s.earlier.edge_map(order.sequence(groups,anchors)[0]))
        results,times=c.update_tables(batch,before,edit,tables)
        trained=c.nonlinear(engine,batch)
        bp=trained["bp"]["weights"]
        if edit is not None:
            old=c.retained_gate(batch,before,edit,prior_bp,bp)
            prev=earlier["records"][idx-1]
            selected=trained[worker.rule(len(live))]["meta"]
            check(prev["rows"]==len(batch.data.y) and setup["changes"]==prev["counts"]["changed"] and
                  abs(selected["objective"]-prev["objective"])<1e-6)
        else:
            old=None
        start=en.mark()
        if source!=old_source:
            views={k:p.features(binary,source) for k,p in panels.items()}
            old_source=source
        panel_ms=en.duration(start)["wall_ms"]
        start=en.mark()
        gates=c.gates(trained,panels,views,old)
        fixed=c.evaluate(batch,results,times,panels,views,gates["bp"]["rates"])
        score_ms=en.duration(start)["wall_ms"]
        rounds.append(dict(tasks=len(live),rows=len(batch.data.y),removed=0 if idx==0 else len(edit.deleted),
                           setup=setup,nonlinear=gates,fixed=fixed,panel_build_ms=panel_ms,score_check_ms=score_ms))
        before=batch
        prior_bp=bp
        tables={k:v[0] for k,v in results.items() if k[1].endswith("delta")}
        del results,trained
    return rounds


def measure(archive,folder,binaries):
    start=en.mark()
    prev=json.loads((HERE/"../edge_replay/results.json").read_bytes())
    binary=binaries/"adaptive"
    check(sha256(binary.read_bytes()).hexdigest()==prev["rust"])
    groups,home=order.corpus(archive)
    rosters=order.orders(groups,home)
    panels={k:order.Panel(folder,k,groups) for k in ("o4","gpt")}
    trials={}
    with ticks.backend() as tick_lib,stream.backend() as (engine,build):
        for name in ("hash0","retail_first"):
            print(name,file=sys.stderr,flush=True)
            trials[name]=scenario(groups,rosters[name],tick_lib,engine,binary,panels,prev["scenarios"][name])
    return dict(trials=trials,build=build,rust=prev["rust"],elapsed=en.duration(start),
                main_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(measure(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,separators=(",",":")))
