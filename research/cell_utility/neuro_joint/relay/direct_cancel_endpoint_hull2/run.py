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
from .replay import replay
from .bounds import SUPPORTS,enclose,situations


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","bounds.py","replay.py",
         "search.py","test_hull2.py","../direct_cancel_graph/fit.json",
         "../direct_cancel_read/source.json","../direct_cancel_sync/selection.json",
         "../direct_cancel_ring_guard/selection.json","../direct_cancel_ring_guard/results.json",
         "../direct_cancel_ring_guard/run.py","../direct_cancel_ring_guard/replay.py",
         "../direct_cancel_value/replay.py","../direct_cancel_cells/model.py","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def solve(rows):
    from .search import propose
    reports = {}
    for tag,names,endpoints,price in situations(rows):
        cases = {}
        for subset in SUPPORTS:
            frames = [enclose(rows[k],subset,endpoints,price) for k in names]
            cases["".join(map(str,subset))] = propose(frames)
        best = max(cases,key=lambda k:cases[k]["lower"])
        reports[tag] = dict(names=names,supports=cases,best=best,
                            lower=cases[best]["lower"],upper=max(v["upper"] for v in cases.values()))
    return reports


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","solve","timing") and direction in ("0","1"),"arguments")
    if stage=="audit":
        def read(key):
            return json.loads((HERE.parent/("direct_cancel_"+key)).read_bytes())
        previous = read("ring_guard/results.json")
        check(previous["source"]==guard_lock(),"prior procedure")
        check(previous["choice"]==read("ring_guard/selection.json")["choice"],"prior choice")
        basic = read("graph/fit.json")
        check(basic["source"]==graph_lock(),"pilot")
        check(read_lock()==read("read/source.json"),"simulator")
        rows = replay(open_fixture(archive),direction=="1",basic["training"],
                      read("sync/selection.json")["choice"],previous)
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
