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
from ..direct_cancel_endpoint_hull2.run import lock as hull_lock
from .replay import select,score


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","weights.py","replay.py",
         "test_wealth18.py","../direct_cancel_graph/fit.json",
         "../direct_cancel_read/source.json","../direct_cancel_sync/selection.json",
         "../direct_cancel_ring_guard/selection.json","../direct_cancel_ring_guard/replay.py",
         "../direct_cancel_endpoint_hull2/audit.json","../direct_cancel_endpoint_hull2/bounds.py",
         "../direct_cancel_memory/memory.py","../direct_cancel_memory/replay.py",
         "../direct_cancel_value/replay.py","../direct_cancel_cells/model.py","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("select","score","timing") and direction in ("0","1"),"arguments")
    def read(key):
        return json.loads((HERE.parent/("direct_cancel_"+key)).read_bytes())
    previous = read("ring_guard/selection.json")
    check(previous["source"]==guard_lock(),"prior procedure")
    basic = read("graph/fit.json")
    check(basic["source"]==graph_lock(),"pilot")
    check(read_lock()==read("read/source.json"),"simulator")
    fx = open_fixture(archive)
    reverse = direction=="1"
    start = now()
    choice,observations,known = select(fx,reverse,basic["training"],
                                     read("sync/selection.json")["choice"],previous)
    elapsed = now()-start
    result = dict(source=source,choice=choice)
    if stage=="select":
        return result
    check(encoded(result)+b"\n"==(HERE/"selection.json").read_bytes(),"forecasts")
    if stage=="timing":
        return dict(commitment=choice["commitment"],select_ns=elapsed)
    audit = read("endpoint_hull2/audit.json")
    check(audit["source"]==hull_lock() and audit["commitment"]==choice["prior"],"old totals")
    result["evaluation"] = score(fx,reverse,observations,known,audit["rows"])
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
