from hashlib import sha256
from pathlib import Path
import json,sys
from time import perf_counter_ns
from ..direct_cancel_scale.run import lock as scale_lock
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_cells.run import lock as prior_lock
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_read.tools import open_fixture
from .replay import fit,select,score


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","observer.py","replay.py","test_occurrence24.py",
         "../direct_cancel_bitmap/replay.py","../direct_cancel_bitmap/sketch.py",
         "../direct_cancel_scale/fit.json","../direct_cancel_scale/replay.py",
         "../direct_cancel_scale/counts.py","../direct_cancel_online/replay.py",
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
    baseline = json.loads((HERE.parent/"direct_cancel_scale/fit.json").read_bytes())
    check(baseline["source"]==scale_lock(),"prior statistics")
    fx = open_fixture(archive)
    reverse = direction=="1"
    start = perf_counter_ns()
    training,tables,known = fit(fx,reverse,baseline["training"])
    fit_time = perf_counter_ns()-start
    result = dict(source=source,training=training)
    if stage=="fit":
        return result
    check(encoded(result)+b"\n"==(HERE/"fit.json").read_bytes(),"training")
    start = perf_counter_ns()
    result["choice"],observations = select(fx,reverse,tables)
    predict_time = perf_counter_ns()-start
    if stage=="select":
        return result
    check(encoded(result)+b"\n"==(HERE/"selection.json").read_bytes(),"forecasts")
    if stage=="timing":
        return dict(commitment=result["choice"]["commitment"],costs=dict(fit_ns=fit_time,predict_ns=predict_time))
    result["evaluation"] = score(fx,reverse,known,training,observations)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
