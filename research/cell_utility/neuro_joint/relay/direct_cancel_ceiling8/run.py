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
from ..direct_cancel_exposure8.run import lock as exposure_lock
from .analysis import score


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","limit.py","analysis.py","run.py",
         "test_ceiling8.py","../direct_cancel_shift8/fit.json","../direct_cancel_shift8/run.py",
         "../direct_cancel_exposure8/audit.json","../direct_cancel_exposure8/run.py",
         "../direct_cancel_exposure8/clock.py","../direct_cancel_quota8/selection.json",
         "../direct_cancel_quota8/run.py","../direct_cancel_quota8/service.py",
         "../direct_cancel_quota8/evaluate.py","../direct_cancel_read/source.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"lock")
    check(stage in ("score","timing") and direction in ("0","1"),"stage")
    def read(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    chosen = read("quota8/selection.json")
    previous = read("exposure8/audit.json")
    earlier = read("shift8/fit.json")
    check(earlier["source"]==shift_lock(),"schedule")
    check(chosen["source"]==quota_lock(),"charges")
    check(previous["source"]==exposure_lock(),"histograms")
    check(read_lock()==read("read/source.json"),"fixture")
    start = now()
    fx = open_fixture(archive)
    streams = census(fx,direction=="1",earlier["fit"])
    prepare = now()-start
    start = now()
    result = dict(source=source,scenarios=score(streams,previous["records"],chosen["receipts"]))
    analysis = now()-start
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","score")
        return dict(census_ns=prepare,ceiling_ns=analysis)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
