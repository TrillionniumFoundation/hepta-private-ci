from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns as now
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_graph.run import lock as graph_lock
from ..direct_cancel_shift8.pilot import prepare
from ..direct_cancel_shift8.run import lock as shift_lock
from .clock import audit
from .ledger import solve


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","risk.py","clock.py","ledger.py","run.py",
         "test_exposure8.py","../direct_cancel_shift8/source.json","../direct_cancel_shift8/selection.json",
         "../direct_cancel_shift8/results.json","../direct_cancel_shift8/run.py",
         "../direct_cancel_shift8/replay.py","../direct_cancel_shift8/rows.py",
         "../direct_cancel_shift8/pilot.py","../direct_cancel_shift8/score.py",
         "../direct_cancel_graph/fit.json","../direct_cancel_read/source.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    check(stage in ("audit","solve","timing") and direction in ("0","1"),"stage")
    def read(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    previous = read("shift8/selection.json")
    check(previous["source"]==shift_lock(),"replay")
    baseline = read("graph/fit.json")
    check(baseline["source"]==graph_lock(),"pilot")
    check(read_lock()==read("read/source.json"),"fixture")
    scored = read("shift8/results.json")
    check(scored["selection"]==source["../direct_cancel_shift8/selection.json"],"paid choices")
    start = now()
    fx = open_fixture(archive)
    census,priors,streams = prepare(fx,direction=="1",baseline["training"])
    check(census==previous["fit"],"key sets")
    construction = now()-start
    if stage=="audit":
        return dict(source=source,records=audit(fx,streams,priors,previous))
    data = (HERE/"audit.json").read_bytes()
    old = json.loads(data)
    check(old["source"]==source,"exposure")
    start = now()
    report = solve(streams,priors,old["records"],scored["evaluation"])
    duration = now()-start
    result = dict(audit=sha256(data).hexdigest(),**report)
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","verifier")
        return dict(prepare_ns=construction,solve_ns=duration)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
