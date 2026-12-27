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
from ..direct_cancel_prior_clock8.run import lock as prior_lock
from .replay import select,census
from .audit import audit


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","blend.py","squares.py","replay.py",
         "audit.py","run.py","test_hedge8.py","../direct_cancel_shift8/fit.json",
         "../direct_cancel_prior_clock8/run.py","../direct_cancel_prior_clock8/selection.json",
         "../direct_cancel_prior_clock8/schedule.py","../direct_cancel_prior_clock8/replay.py",
         "../direct_cancel_prior_clock8/evaluate.py","../direct_cancel_graph/edges.py",
         "../direct_cancel_outside/tree.py","../direct_cancel_cells/model.py","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("select","score","timing") and direction in ("0","1"),"stage")
    def read(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    earlier = read("shift8/fit.json")
    previous = read("quota8/selection.json")
    plan = read("prior_clock8/selection.json")
    check(plan["source"]==prior_lock(),"boundaries")
    check(previous["source"]==quota_lock(),"purchases")
    check(earlier["source"]==shift_lock(),"order")
    check(read_lock()==read("read/source.json"),"fixture")
    t = now()
    fx = open_fixture(archive)
    streams = census(fx,direction=="1",earlier["fit"])
    prepare = now()-t
    t = now()
    heads,tapes,stats = select(fx,streams,previous["receipts"],plan["choice"])
    duration = now()-t
    selected = dict(source=source,commitments=heads)
    if stage=="select":
        return selected
    check((HERE/"selection.json").read_bytes()==encoded(selected)+b"\n","forecasts")
    t = now()
    baseline = read("prior_clock8/results.json")
    check(baseline["selection"]==source["../direct_cancel_prior_clock8/selection.json"],"comparison")
    prior = baseline["evaluation"]["scenarios"]
    result = dict(selection=sha256((HERE/"selection.json").read_bytes()).hexdigest(),
                  comparison=sha256(encoded(baseline)+b"\n").hexdigest(),
                  evaluation=audit(fx.tools,tapes,stats,prior,heads))
    verify = now()-t
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","verification")
        return dict(census_ns=prepare,replay_ns=duration,audit_ns=verify)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
