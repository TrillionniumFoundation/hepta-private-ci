from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_value.replay import q
from ..direct_cancel_online.run import lock as anchor_lock,reduce_lock,graph_lock,prior_lock,read_lock
from ..direct_cancel_online.replay import fit,schedule,ORDERS
from ..direct_cancel_online.blend import CENTERS,geometry
from ..direct_cancel_suffix.run import lock as prior_suffix,audited
from ..direct_cancel_suffix.envelope import PRICES,ceilings,bound,replay
from ..direct_cancel_reach.attainable import tighten
from ..direct_cancel_reach.run import lock as reach_lock
from .joint import intervals,trial


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","joint.py","test_path.py",
         "../direct_cancel_reach/source.json","../direct_cancel_reach/results.json",
         "../direct_cancel_suffix/source.json","../direct_cancel_suffix/results.json",
         "../direct_cancel_online/selection.json","../direct_cancel_online/source.json",
         "../direct_cancel_graph/fit.json","../direct_cancel_reduce/source.json",
         "../../../inputs.json","../../../prefix.py","../direct_cancel_read/source.json",
         "../direct_cancel_cells/fit.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def record(rows,terms,h):
    _,sharp,_ = tighten(rows,terms,h)
    dom = intervals(rows,h)
    results = {}
    for p in PRICES:
        limits = bound(rows,sharp,h,p)
        r = trial(rows,sharp,dom,h,p,limits["single"],limits["upper"])
        # Keep the actually replayed schedules inside each lower bound as well.
        for selected in (set(range(len(rows))),set(range(0,len(rows),4))):
            gain,cost = replay(rows,sharp,h,selected)
            r["lower"] = max(r["lower"],gain-p*cost)
        r["gap"] = r["upper"]-r["lower"]
        check(r["gap"]>=0,"bounds")
        results[str(p)] = r
    return dict(n=len(rows),results=results)


def join(records,baseline):
    prices = {}
    for p in PRICES:
        tag = str(p)
        previous = baseline["prices"][tag]
        rows = [r["results"][tag] for r in records]
        total = {k:q(sum(r[k] for r in rows)) for k in rows[0]}
        check(total["old"]==previous["sharp"] and total["single"]==previous["single"],"parity")
        total["static"] = previous["static"]
        total["low_margin"] = total["lower"]-total["static"]
        total["high_margin"] = total["upper"]-total["static"]
        total["improved"] = sum(r["upper"]<r["old"] for r in rows)
        total["exact"] = sum(r["upper"]==r["lower"] for r in rows)
        total["largest_interval"] = q(max(r["gap"] for r in rows))
        prices[tag] = total
    return dict(tasks=sum(r["n"] for r in records),receivers=len(records),prices=prices)


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","timing") and direction in ("0","1"),"arguments")
    def fetch(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    check(prior_lock()==fetch("cells/fit.json")["source"] and read_lock()==fetch("read/source.json"),"prior")
    proof = fetch("reach/results.json")
    check(reach_lock()==proof["source"]==fetch("reach/source.json"),"previous bound")
    check(prior_suffix()==fetch("suffix/source.json"),"suffix")
    anchor = fetch("online/selection.json")
    check(anchor_lock()==anchor["source"]==fetch("online/source.json"),"online")
    check(reduce_lock()==fetch("reduce/source.json"),"tree")
    baseline = fetch("graph/fit.json")
    check(baseline["source"]==graph_lock(),"model")
    fx = open_fixture(archive)
    reverse = direction=="1"
    training,tables,numbers = fit(fx,reverse,baseline["training"])
    streams,bill = schedule(fx,reverse,tables)
    check(training==anchor["training"] and bill==anchor["choice"]["setup"],"setup")
    truth,audit_bill = audited(fx,reverse,numbers)
    start = perf_counter_ns()
    results = {}
    for orientation in ORDERS:
        block = {"half":{}}
        for (name,c),items in sorted(streams.items()):
            if name!="full":
                continue
            rows = []
            for _,k,u,case,a,b in items:
                label,n = truth[k]
                rows.append((*geometry(a,b,label),n))
            if orientation=="reverse":
                rows.reverse()
            terms = ceilings(rows)
            for key,h in (("half",CENTERS["half"]),):
                block[key][name,c] = record(rows,terms,h)
        for key,records in block.items():
            for name,panels in (("all",("full",)),):
                tag = orientation+"/"+key+"/"+name
                results[tag] = join([r for (label,c),r in records.items() if label in panels],proof["results"][tag])
    costs = dict(audit_ns=perf_counter_ns()-start)
    if stage=="timing":
        return dict(commitment=sha256(encoded(results)).hexdigest(),costs=costs)
    return dict(source=source,training=training,setup=bill,audit=audit_bill,results=results)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
