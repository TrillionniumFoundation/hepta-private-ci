from hashlib import sha256
from pathlib import Path
import json,sys
from time import perf_counter_ns as now
from tempfile import TemporaryDirectory
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_graph.run import lock as graph_lock
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_ring_guard.run import lock as guard_lock
from ..direct_cancel_wealth18.run import lock as learner_lock
from ..direct_cancel_wealth18.replay import select
from .bench import inspect_frames,trial,compile_loop,PASSES,ROUNDS
from .native import build


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","native.py","generate.py","bench.py",
         "request.c","loop.c","test_native18.py","../direct_cancel_delta/request.hepta",
         "../direct_cancel_wealth18/weights.py","../direct_cancel_wealth18/source.json",
         "../direct_cancel_wealth18/replay.py","../direct_cancel_read/source.json",
         "../direct_cancel_inside/rebuild.py","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","timing") and direction in ("0","1"),"arguments")
    def read(key):
        return json.loads((HERE.parent/("direct_cancel_"+key)).read_bytes())
    previous = read("ring_guard/selection.json")
    check(previous["source"]==guard_lock(),"prior procedure")
    basic = read("graph/fit.json")
    check(basic["source"]==graph_lock(),"pilot")
    check(read_lock()==read("read/source.json"),"simulator")
    trained = read("wealth18/selection.json")
    check(trained["source"]==learner_lock(),"procedure")
    fx = open_fixture(archive)
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        fns,provenance,times = build(directory)
        lib,driver,more = compile_loop(directory)
        start = now()
        choice,streams,_ = select(fx,direction=="1",basic["training"],
                                   read("sync/selection.json")["choice"],previous)
        elapsed = now()-start
        check(trained["choice"]==choice,"same paid path")
        start = now()
        cases = inspect_frames(fns,streams)
        verify = now()-start
        audit,measure = trial(lib,fns,cases,stage=="timing")
    result = dict(source=source,choice=choice["commitment"],kernels=provenance,driver=driver,
                  audit=audit,passes=PASSES,rounds=ROUNDS)
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","native replay")
        return dict(choice=result["choice"],stages=dict(**times,**more,select=elapsed,verify=verify),
                    panels=measure)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
