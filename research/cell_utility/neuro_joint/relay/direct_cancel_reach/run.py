from fractions import Fraction as F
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
from ..direct_cancel_suffix.envelope import PRICES,ceilings,first_terms,bound,replay
from .attainable import tighten


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","attainable.py","test_reach.py",
         "../direct_cancel_suffix/source.json","../direct_cancel_suffix/results.json",
         "../direct_cancel_online/selection.json","../direct_cancel_online/source.json",
         "../direct_cancel_graph/fit.json","../direct_cancel_reduce/source.json",
         "../../../inputs.json","../../../prefix.py","../direct_cancel_read/source.json",
         "../direct_cancel_cells/fit.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def record(rows,terms,h):
    count,sharp,details = tighten(rows,terms,h)
    first = first_terms(rows,terms,h)
    lower = max(F(0),max(x/t[2] for x,t in zip(first,rows)))
    highest = max(z[2]/r[2] for z,r in zip(sharp,rows))
    check(lower<=highest,"threshold order")
    results = {}
    for p in PRICES:
        loose,simple,tight = [bound(rows,t,h,p) for t in (terms,count,sharp)]
        check(loose["upper"]>=simple["upper"]>=tight["upper"],"nesting")
        results[str(p)] = dict(prior=loose["upper"],weight=simple["upper"],
                               sharp=tight["upper"],single=tight["single"])
    # Also verify observed schedules do not violate the local contribution bounds.
    for selected in (set(range(len(rows))),set(range(0,len(rows),4))):
        gain,cost = replay(rows,sharp,h,selected)
        for p in PRICES:
            check(gain-p*cost<=results[str(p)]["sharp"],"trace")
    return dict(n=len(rows),high=highest,low=lower,results=results,
                changed=[sum(r[i] for r in details) for i in range(3)])


def join(records,baseline):
    prices = {}
    for p in PRICES:
        tag = str(p)
        previous = baseline["totals"][tag]
        totals = {k:q(sum(r["results"][tag][k] for r in records))
                  for k in ("prior","weight","sharp","single")}
        check(totals["prior"]==previous["upper"] and totals["single"]==previous["single"],"frozen")
        totals["static"] = previous["static"]
        totals["delta"] = totals["sharp"]-totals["static"]
        prices[tag] = totals
    high = q(max(r["high"] for r in records))
    low = q(max(r["low"] for r in records))
    check(low==baseline["low"] and high<=baseline["high"],"rates")
    return dict(tasks=sum(r["n"] for r in records),prices=prices,low=low,high=high,
                changed=[sum(r["changed"][i] for r in records) for i in range(3)])


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","timing") and direction in ("0","1"),"arguments")
    def fetch(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    check(prior_lock()==fetch("cells/fit.json")["source"] and read_lock()==fetch("read/source.json"),"prior")
    proof = fetch("suffix/results.json")
    check(prior_suffix()==proof["source"]==fetch("suffix/source.json"),"previous bound")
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
        block = {key:{} for key in CENTERS}
        for (name,c),items in sorted(streams.items()):
            rows = []
            for _,k,u,case,a,b in items:
                label,n = truth[k]
                rows.append((*geometry(a,b,label),n))
            if orientation=="reverse":
                rows.reverse()
            terms = ceilings(rows)
            for key,h in CENTERS.items():
                block[key][name,c] = record(rows,terms,h)
        for key,records in block.items():
            for name,panels in (("all",("full",)),("unseen",("0","1")),("0",("0",)),("1",("1",))):
                tag = orientation+"/"+key+"/"+name
                results[tag] = join([r for (label,c),r in records.items() if label in panels],proof["results"][tag])
    costs = dict(audit_ns=perf_counter_ns()-start)
    if stage=="timing":
        return dict(commitment=sha256(encoded(results)).hexdigest(),costs=costs)
    return dict(source=source,training=training,setup=bill,audit=audit_bill,results=results)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
