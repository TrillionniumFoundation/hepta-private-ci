from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns as now
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_shift8.run import lock as shift_lock
from ..direct_cancel_quota8.run import lock as quota_lock
from ..direct_cancel_quota8.service import census
from .replay import select
from .evaluate import audit


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","schedule.py","frames.py","replay.py",
         "evaluate.py","run.py","test_clock8.py","../direct_cancel_shift8/fit.json",
         "../direct_cancel_shift8/run.py","../direct_cancel_quota8/selection.json",
         "../direct_cancel_quota8/run.py","../direct_cancel_quota8/service.py",
         "../direct_cancel_quota8/evaluate.py","../direct_cancel_read/source.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    check(stage in ("select","score","timing") and direction in ("0","1"),"stage")
    def read(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    earlier = read("shift8/fit.json")
    previous = read("quota8/selection.json")
    check(previous["source"]==quota_lock(),"purchases")
    check(earlier["source"]==shift_lock(),"clock")
    check(read_lock()==read("read/source.json"),"fixture")
    start = now()
    fx = open_fixture(archive)
    streams = census(fx,direction=="1",earlier["fit"])
    prepare = now()-start
    start = now()
    choice,tapes = select(fx,streams,previous["receipts"])
    duration = now()-start
    decided = dict(source=source,choice=choice)
    if stage=="select":
        return decided
    check((HERE/"selection.json").read_bytes()==encoded(decided)+b"\n","forecasts and receipts")
    start = now()
    result = dict(selection=sha256((HERE/"selection.json").read_bytes()).hexdigest(),
                  evaluation=audit(fx.tools,choice,tapes))
    validate = now()-start
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","verification")
        return dict(prepare_ns=prepare,clock_forecast_ns=duration,audit_ns=validate)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
