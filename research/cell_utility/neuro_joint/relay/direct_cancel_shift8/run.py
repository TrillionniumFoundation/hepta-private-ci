from hashlib import sha256
from pathlib import Path
import json,sys
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_graph.run import lock as graph_lock
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_read.tools import open_fixture
from .pilot import prepare
from .replay import select
from .score import score


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","pilot.py","rows.py","replay.py","score.py",
         "test_shift8.py","../direct_cancel_read/source.json","../direct_cancel_read/task.py",
         "../direct_cancel_read/replay.py","../direct_cancel_graph/fit.json","../direct_cancel_graph/edges.py",
         "../direct_cancel_graph/replay.py","../direct_cancel_cells/model.py","../direct_cancel_memory/replay.py",
         "../direct_cancel_value/replay.py","../direct_cancel_outside/tree.py","../direct_cancel_reduce/tree.py",
         "../direct_cancel_wealth18/weights.py","../direct_cancel_context8/ledger.py","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("fit","select","score","timing") and direction in ("0","1"),"stage")
    def read(name):
        return json.loads((HERE/name).read_bytes())
    basic = read("../direct_cancel_graph/fit.json")
    check(basic["source"]==graph_lock(),"pilot")
    check(read_lock()==read("../direct_cancel_read/source.json"),"fixture lock")
    t = now()
    fx = open_fixture(archive)
    opened = now()-t
    t = now()
    census,priors,streams = prepare(fx,direction=="1",basic["training"])
    elapsed = now()-t
    pilot = dict(source=source,fit=census)
    if stage=="fit":
        return pilot
    check(pilot==read("fit.json"),"reconstructed counts")
    t = now()
    choice,trials,parts = select(fx,priors,streams)
    duration = now()-t
    selection = dict(**pilot,choice=choice)
    if stage=="select":
        return selection
    check(selection==read("selection.json"),"same forecast and paid events")
    t = now()
    result = dict(selection=sha256((HERE/"selection.json").read_bytes()).hexdigest(),
                  evaluation=score(fx,choice,trials))
    audit = now()-t
    if stage=="timing":
        check(result==read("results.json"),"score")
        return dict(open_ns=opened,pilot_ns=elapsed,all_policies_ns=duration,
                    score_ns=audit,parts_ns=parts)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
