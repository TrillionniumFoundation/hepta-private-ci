from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns as now
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_shift8.run import lock as shift_lock
from .service import census,select
from .evaluate import audit


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","service.py","evaluate.py","run.py",
         "test_quota8.py","../direct_cancel_shift8/source.json","../direct_cancel_shift8/fit.json",
         "../direct_cancel_shift8/run.py","../direct_cancel_shift8/pilot.py",
         "../direct_cancel_shift8/replay.py","../direct_cancel_shift8/rows.py",
         "../direct_cancel_shift8/score.py","../direct_cancel_outside/tree.py",
         "../direct_cancel_read/task.py","../direct_cancel_read/source.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    def read(name):
        return json.loads((HERE/name).read_bytes())
    check(source==read("source.json"),"program")
    check(stage in ("select","score","timing") and direction in ("0","1"),"stage")
    earlier = read("../direct_cancel_shift8/fit.json")
    check(earlier["source"]==shift_lock()==read("../direct_cancel_shift8/source.json"),"earlier")
    check(read_lock()==read("../direct_cancel_read/source.json"),"fixture")
    start = now()
    fx = open_fixture(archive)
    streams = census(fx,direction=="1",earlier["fit"])
    prepare = now()-start
    start = now()
    choice,traces = select(fx,streams)
    duration = now()-start
    selection = dict(source=source,receipts=choice)
    if stage=="select":
        return selection
    check(selection==read("selection.json"),"same forecasts, bills and purchased outcomes")
    start = now()
    result = dict(selection=sha256((HERE/"selection.json").read_bytes()).hexdigest(),
                  evaluation=audit(fx,choice,traces))
    verify = now()-start
    if stage=="timing":
        check(result==read("results.json"),"audit")
        return dict(prepare_ns=prepare,acquire_predict_ns=duration,audit_ns=verify)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
