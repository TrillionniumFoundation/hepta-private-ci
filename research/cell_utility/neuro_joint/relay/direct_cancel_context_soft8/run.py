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
from ..direct_cancel_wealth18.run import lock as policy_lock
from ..direct_cancel_context8.run import lock as context_lock
from ..direct_cancel_context8.ledger import terms,distribute,table_values,search,PRICES
from .replay import ALL,FEATURES,audit as classify
from .witness import allowance,MODES,MASS


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","witness.py","replay.py","barrier.py",
         "test_soft8.py","../direct_cancel_context8/source.json","../direct_cancel_context8/audit.json",
         "../direct_cancel_context8/results.json","../direct_cancel_context8/ledger.py",
         "../direct_cancel_context8/run.py","../direct_cancel_memory/replay.py",
         "../direct_cancel_read/task.py","../direct_cancel_pair_sum/schedule.py",
         "../direct_cancel_wealth18/selection.json","../direct_cancel_wealth18/results.json",
         "../direct_cancel_wealth18/replay.py","../direct_cancel_wealth18/weights.py","../direct_cancel_graph/fit.json",
         "../direct_cancel_read/source.json","../direct_cancel_sync/selection.json",
         "../direct_cancel_ring_guard/selection.json","../direct_cancel_ring_guard/results.json",
         "../direct_cancel_ring_guard/run.py","../direct_cancel_ring_guard/replay.py",
         "../direct_cancel_value/replay.py","../direct_cancel_cells/model.py","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def diagonal(grams):
    return [[r[i] for i,r in enumerate(g)] for g in grams]


def solve(rows,earlier):
    from .barrier import propose
    out = {}
    for feature in ALL:
        m = {k:v["grams"][feature] for k,v in rows.items()}
        values = {k:table_values(diagonal(g)) for k,g in m.items()}
        for scope in ("all","combined"):
            keys = sorted(k for k in rows if scope=="all" or "side" not in k)
            for mode in PRICES:
                name = f"{scope}/{mode}/{feature}"
                fixed = search([terms(rows[k],mode) for k in keys],[values[k] for k in keys])
                item = dict(keys=keys,**fixed)
                if feature in FEATURES:
                    check(item==earlier["reports"][name],"deterministic parity")
                check(distribute(item["table"])==14,"single choice")
                if mode=="matched":
                    same = out[f"{scope}/free/{feature}"]
                    check(item==same["hard"],"same price")
                    check(all(allowance(rows[k],mode)==allowance(rows[k],"free") for k in keys),"same bill")
                    out[name] = same
                    continue
                frames = [(allowance(rows[k],mode),m[k]) for k in keys]
                data = {v:propose(frames,v) for v in MODES}
                sample,average = data["sample"],data["average"]
                check(sample["lower"]*MASS<=average["upper"],"ordering")
                out[name] = dict(hard=item,**data)
    return out


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","solve","timing") and direction in ("0","1"),"arguments")
    if stage=="audit":
        def read(key):
            return json.loads((HERE.parent/("direct_cancel_"+key)).read_bytes())
        previous = read("wealth18/results.json")
        check(previous["source"]==policy_lock(),"prior procedure")
        check(previous["choice"]==read("wealth18/selection.json")["choice"],"prior choice")
        prior = read("ring_guard/selection.json")
        check(prior["source"]==guard_lock(),"earlier procedure")
        basic = read("graph/fit.json")
        check(basic["source"]==graph_lock(),"pilot")
        check(read_lock()==read("read/source.json"),"simulator")
        old = read("context8/audit.json")
        check(old["source"]==context_lock(),"earlier contexts")
        rows = classify(open_fixture(archive),direction=="1",basic["training"],
                      read("sync/selection.json")["choice"],prior,previous,old)
        return dict(source=source,**rows)
    raw = (HERE/"audit.json").read_bytes()
    audit = json.loads(raw)
    check(audit["source"]==source,"audit")
    prior = (HERE.parent/"direct_cancel_context8/audit.json").read_bytes()
    earlier = json.loads((HERE.parent/"direct_cancel_context8/results.json").read_bytes())
    check(earlier["audit"]==sha256(prior).hexdigest(),"earlier choices")
    start = now()
    reports = solve(audit["rows"],earlier)
    elapsed = now()-start
    result = dict(audit=sha256(raw).hexdigest(),reports=reports)
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","solve")
        return dict(audit=result["audit"],solve_ns=elapsed)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
