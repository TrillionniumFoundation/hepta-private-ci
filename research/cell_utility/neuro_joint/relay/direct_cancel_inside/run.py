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
from tempfile import TemporaryDirectory
from ..direct_cancel_delta.native import build
from ..direct_cancel_delta.replay import fit,select
from ..direct_cancel_delta.run import lock as delta_lock
from .bench import compile_loop,trial,Recording


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","bench.py","loop.c","test_inside.py",
         "../direct_cancel_delta/source.json","../direct_cancel_delta/selection.json",
         "../direct_cancel_memory/results.json",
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
    check(stage in ("audit","timing") and direction in ("0","1"),"arguments")
    previous = json.loads((HERE.parent/"direct_cancel_cells/fit.json").read_bytes())
    check(previous["source"]==prior_lock(),"model")
    check(read_lock()==json.loads((HERE.parent/"direct_cancel_read/source.json").read_bytes()),"simulator")
    baseline = json.loads((HERE.parent/"direct_cancel_graph/fit.json").read_bytes())
    check(baseline["source"]==graph_lock(),"prior statistics")
    check(reduce_lock()==json.loads((HERE.parent/"direct_cancel_reduce/source.json").read_bytes()),"tree")
    fx = open_fixture(archive)
    reverse = direction=="1"
    start = perf_counter_ns()
    training,tables,known = fit(fx,reverse,baseline["training"])
    fit_time = perf_counter_ns()-start
    result = dict(source=source,training=training)
    online = json.loads((HERE.parent/"direct_cancel_online/selection.json").read_bytes())
    check(online_lock()==online["source"],"online")
    ref = json.loads((HERE.parent/"direct_cancel_memory/selection.json").read_bytes())
    check(ref["source"]==memory_lock() and ref["training"]==training,"same fit")
    old = json.loads((HERE.parent/"direct_cancel_delta/selection.json").read_bytes())
    check(delta_lock()==old["source"],"delta")
    with TemporaryDirectory() as d:
        functions,meta,costs = build(Path(d))
        check(all(old["native"][k]==meta[k] for k in ("source","c_source","binding","driver","flags")),
              "changed source, driver, flags or compiler")
        rec = Recording(functions)
        result["native"] = meta
        result["same_build"] = {k:old["native"][k]==meta[k] for k in ("hia","c","gcc")}
        choice,_,extra = select(fx,reverse,tables,rec,ref["choice"])
        check(encoded(choice)==encoded(old["choice"]) and training==old["training"],"same input stream")
        result["choice"] = choice
        lib,metadata,control = compile_loop(Path(d))
        result["loop"] = metadata
        result["audit"],timings = trial(lib,rec,stage=="timing")
    if stage=="timing":
        return dict(commitment=sha256(encoded(result["audit"])).hexdigest(),
                    costs=dict(fit_ns=fit_time,replay_ns=extra["replay_ns"],previous_ns=extra["previous_ns"],
                               **costs,**control,**timings))
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
