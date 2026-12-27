from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_graph.run import lock as graph_lock
from ..direct_cancel_shift8.run import lock as shift_lock
from ..direct_cancel_shift8.pilot import prepare
from ..direct_cancel_shift8.replay import select
from ..direct_cancel_wealth_native18.bench import compile_loop
from .bench import capture,trial,ARMS,ROUNDS,PASSES
from .kernels import build


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","kernels.py","generate.py","bench.py","run.py",
         "request.c","test_native8.py","../direct_cancel_delta/request.hepta",
         "../direct_cancel_wealth_native18/loop.c","../direct_cancel_wealth_native18/bench.py",
         "../direct_cancel_wealth_native18/native.py","../direct_cancel_inside/rebuild.py",
         "../direct_cancel_shift8/rows.py","../direct_cancel_shift8/pilot.py",
         "../direct_cancel_shift8/replay.py","../direct_cancel_shift8/run.py",
         "../direct_cancel_shift8/selection.json","../direct_cancel_shift8/source.json",
         "../direct_cancel_graph/fit.json","../direct_cancel_read/source.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","timing") and direction in ("0","1"),"stage")
    def read(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    previous = read("shift8/selection.json")
    check(previous["source"]==shift_lock(),"prior source")
    baseline = read("graph/fit.json")
    check(baseline["source"]==graph_lock(),"pilot")
    check(read_lock()==read("read/source.json"),"fixture")
    with TemporaryDirectory() as temp:
        path = Path(temp)
        fns,compiled,setup = build(path)
        loop,driver,more = compile_loop(path)
        start = now()
        fx = open_fixture(archive)
        census,priors,streams = prepare(fx,direction=="1",baseline["training"])
        check(census==previous["fit"],"census")
        selection,records,_ = select(fx,priors,streams)
        check(selection==previous["choice"],"paid events")
        replay = now()-start
        start = now()
        batches,record = capture(priors,records,selection)
        elapsed = now()-start
        audit,measurements = trial(loop,fns,batches,stage=="timing")
    result = dict(source=source,build=compiled,driver=driver,capture=record,
                  arms=ARMS,rounds=ROUNDS,passes=PASSES,audit=audit)
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","native receipt")
        return dict(stages=dict(**setup,**more,replay=replay,capture=elapsed),panels=measurements)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
