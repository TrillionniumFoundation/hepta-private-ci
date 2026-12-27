from hashlib import sha256
from tempfile import TemporaryDirectory
import sys,json
from prefix import root,encoded
from ..direct_repeated.study import check
from ..direct_poll_edge.run import lock as edge_lock
from .interface import HERE,Path,build
from .corpus import corpus
from .timing import measure


FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_native.py","next.c","next.hepta",
         "interface.py","timing.py","corpus.py","../../../inputs.json","../../../prefix.py",
         "../direct_poll_edge/run.py","../direct_poll_edge/results.json","../direct_poll_edge/series.py",
         "../direct_poll_edge/bridge.py","../direct_poll_tree/run.py","../direct_poll_tree/optimize.py",
         "../direct_poll_tree/profiles.py","../direct_poll_unit/hull.py","../direct_poll_stop/run.py",
         "../direct_poll_stop/policy.py","../direct_poll_stop/learn.py","../direct_poll_curve/sweep.py",
         "../direct_lag_range/metrics.py","../direct_lag_range/sweep.py","../direct_tick_fold/codec.py",
         "../direct_queue/replay.py","../direct_repeated/study.py","../direct_repeated/training.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order,target):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"program lock")
    check(stage=="replay" and order in ("0","1"),"arguments")
    old = json.loads((HERE/"../direct_poll_edge/results.json").read_bytes())
    check(old["source"]==edge_lock(),"prior")
    reverse = order=="1"
    with TemporaryDirectory() as temp:
        ops,built,build_clock = build(Path(temp))
        x,y,stats,construction = corpus(archive,old,reverse)
        timings = measure(ops,x,y,reverse)
    result = dict(source=source,prior=root(old),built=built,records=stats)
    Path(target).write_bytes(encoded(dict(parent=root(result),reverse=reverse,
        build=build_clock,construction=construction,measure=timings))+b"\n")
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
