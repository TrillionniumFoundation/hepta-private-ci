from hashlib import sha256
from pathlib import Path
import json,sys
from time import perf_counter_ns
from ..direct_cancel_graph.run import lock as graph_lock
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_cells.run import lock as prior_lock
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_reduce.run import lock as reduce_lock
from ..direct_cancel_online.run import lock as online_lock
from ..direct_cancel_memory.run import lock as memory_lock
from ..direct_cancel_sync.run import lock as sync_lock
from ..direct_cancel_cuts.run import lock as cuts_lock
from ..direct_cancel_cuts.replay import fit,select
from .training import fit as train_trees
from .replay import score


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","trees.py","training.py","replay.py","test_branch.py",
         "../direct_cancel_cuts/source.json","../direct_cancel_cuts/selection.json",
         "../direct_cancel_outside/source.json","../direct_cancel_outside/results.json",
         "../direct_cancel_sync/source.json","../direct_cancel_sync/selection.json","../direct_cancel_memory/results.json",
         "../direct_cancel_memory/source.json","../direct_cancel_memory/selection.json",
         "../direct_cancel_online/selection.json","../direct_cancel_graph/results.json",
         "../direct_cancel_reduce/source.json",
         "../direct_cancel_graph/fit.json",
         "../../../inputs.json","../../../prefix.py","../direct_cancel_cells/run.py","../direct_cancel_read/source.json",
         "../direct_cancel_cells/fit.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("fit","select","score","timing") and direction in ("0","1"),"arguments")
    previous = json.loads((HERE.parent/"direct_cancel_cells/fit.json").read_bytes())
    check(previous["source"]==prior_lock(),"model")
    check(read_lock()==json.loads((HERE.parent/"direct_cancel_read/source.json").read_bytes()),"simulator")
    baseline = json.loads((HERE.parent/"direct_cancel_graph/fit.json").read_bytes())
    check(baseline["source"]==graph_lock(),"prior statistics")
    check(reduce_lock()==json.loads((HERE.parent/"direct_cancel_reduce/source.json").read_bytes()),"tree")
    fx = open_fixture(archive)
    reverse = direction=="1"
    start = perf_counter_ns()
    learned = train_trees(fx,reverse,baseline["training"])
    tree_time = perf_counter_ns()-start
    record = dict(source=source,learned=learned)
    if stage=="fit":
        return record
    check(encoded(record)+b"\n"==(HERE/"fit.json").read_bytes(),"prior tree choices")
    start = perf_counter_ns()
    training,tables,known = fit(fx,reverse,baseline["training"])
    fit_time = perf_counter_ns()-start
    result = dict(source=source,training=training)
    online = json.loads((HERE.parent/"direct_cancel_online/selection.json").read_bytes())
    check(online_lock()==online["source"],"online")
    ref = json.loads((HERE.parent/"direct_cancel_memory/selection.json").read_bytes())
    check(ref["source"]==memory_lock() and ref["training"]==training,"same fit")
    old = json.loads((HERE.parent/"direct_cancel_sync/selection.json").read_bytes())
    check(sync_lock()==old["source"],"sync")
    result["choice"],observations,extra = select(fx,reverse,tables,ref["choice"],old["choice"])
    previous_cuts = json.loads((HERE.parent/"direct_cancel_cuts/selection.json").read_bytes())
    check(cuts_lock()==previous_cuts["source"] and previous_cuts["training"]==training,"prior fits")
    check(encoded(previous_cuts["choice"])==encoded(result["choice"]),"same forecasts")
    result["learned"] = learned
    if stage=="select":
        return result
    check(encoded(result)+b"\n"==(HERE/"selection.json").read_bytes(),"forecasts")
    if stage=="timing":
        return dict(commitment=result["choice"]["commitment"],costs=dict(fit_ns=fit_time,train_trees_ns=tree_time,**extra))
    result["evaluation"] = score(fx,reverse,known,observations,learned)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
