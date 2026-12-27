from hashlib import sha256
from tempfile import TemporaryDirectory
import sys,json
from prefix import root,encoded
from ..direct_repeated.study import check,serialize
from ..direct_poll_adapt.run import lock as adapt_lock
from .interface import HERE,Path,build,stamp,elapsed
from .machine import HORIZONS,make
from .replay import driver,measured


FILES = ("__init__.py","PLAN.md","PROOF.md","test_state.py","run.py","interface.py",
         "machine.py","replay.py","next.c","next.hepta","../../../inputs.json","../../../prefix.py",
         "../direct_poll_adapt/results.json","../direct_poll_adapt/count.py","../direct_poll_adapt/run.py",
         "../direct_repeated/study.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order,target):
    source = lock()
    check(stage=="replay" and order in ("0","1"),"arguments")
    check(source==json.loads((HERE/"source.json").read_bytes()),"sources")
    old = json.loads((HERE/"../direct_poll_adapt/results.json").read_bytes())
    check(old["source"]==adapt_lock(),"prior")
    reverse = order=="1"
    cases = {r["bound"]:r for r in old["cases"].values()}
    clocks,records = {},{}
    with TemporaryDirectory() as tmp:
        ops,meta,build_clock = build(Path(tmp))
        for n in (HORIZONS[::-1] if reverse else HORIZONS):
            case = cases[n]
            check(case["achieved"]==n and case["tested"][-1]["offset"]==-30,"matched scheduler")
            t = stamp()
            x,y,summary = make(n,case["witness"])
            clocks[n] = dict(construction=elapsed(t),driver=driver(ops,x,y,reverse))
            report,clock = measured(ops,n,reverse)
            clocks[n]["wire"] = clock
            check(report["complete"]==dict(bytes=6*n+3,steps=n,partial=0,terminal=3),"framing")
            records[n] = dict(**summary,transport=report)
    result = serialize(dict(source=source,prior=root(old),built=meta,records=records))
    Path(target).write_bytes(encoded(serialize(dict(parent=root(result),build=build_clock,
        cases=clocks,reverse=reverse)))+b"\n")
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
