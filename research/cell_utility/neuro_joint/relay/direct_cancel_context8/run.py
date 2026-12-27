from hashlib import sha256
from pathlib import Path
import json,sys
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_graph.run import lock as graph_lock
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_ring_guard.run import lock as guard_lock
from ..direct_cancel_wealth18.run import lock as policy_lock
from .replay import audit as classify
from .ledger import solve


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","ledger.py","replay.py",
         "test_context8.py","../direct_cancel_pair_sum/schedule.py",
         "../direct_cancel_wealth18/selection.json","../direct_cancel_wealth18/results.json",
         "../direct_cancel_wealth18/replay.py","../direct_cancel_wealth18/weights.py","../direct_cancel_graph/fit.json",
         "../direct_cancel_read/source.json","../direct_cancel_sync/selection.json",
         "../direct_cancel_ring_guard/selection.json","../direct_cancel_ring_guard/results.json",
         "../direct_cancel_ring_guard/run.py","../direct_cancel_ring_guard/replay.py",
         "../direct_cancel_value/replay.py","../direct_cancel_cells/model.py","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","solve","timing") and direction in ("0","1"),"arguments")
    if stage=="audit":
        def read(key):
            return json.loads((HERE.parent/("direct_cancel_"+key)).read_bytes())
        previous = read("wealth18/results.json")
        check(previous["source"]==policy_lock(),"prior procedure")
        check(previous["choice"]==read("wealth18/selection.json")["choice"],"prior choice")
        prior = read("ring_guard/selection.json")
        check(prior["source"]==guard_lock(),"earlier procedure")
        basic = read("graph/fit.json")
        check(basic["source"]==graph_lock(),"pilot")
        check(read_lock()==read("read/source.json"),"simulator")
        rows = classify(open_fixture(archive),direction=="1",basic["training"],
                      read("sync/selection.json")["choice"],prior,previous)
        return dict(source=source,commitment=previous["choice"]["commitment"],rows=rows)
    raw = (HERE/"audit.json").read_bytes()
    audit = json.loads(raw)
    check(audit["source"]==source,"audit")
    start = now()
    reports = solve(audit["rows"])
    elapsed = now()-start
    result = dict(audit=sha256(raw).hexdigest(),reports=reports)
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","solve")
        return dict(audit=result["audit"],solve_ns=elapsed)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
