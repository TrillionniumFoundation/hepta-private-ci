from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_read.task import account_split,order,decide
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_value.replay import partition,q
from ..direct_cancel_online.run import lock as anchor_lock,reduce_lock,graph_lock,prior_lock,read_lock
from ..direct_cancel_online.replay import fit,schedule,ORDERS
from ..direct_cancel_online.blend import CENTERS,geometry,objective
from .envelope import PRICES,ceilings,replay,first_terms,bound


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","envelope.py","test_suffix.py",
         "../direct_cancel_online/selection.json","../direct_cancel_online/source.json",
         "../direct_cancel_graph/fit.json","../direct_cancel_reduce/source.json",
         "../../../inputs.json","../../../prefix.py","../direct_cancel_read/source.json",
         "../direct_cancel_cells/fit.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def audited(fx,reverse,numbers):
    _,held = account_split(fx.accounts)
    labels = {}
    bill = Counter()
    for k,u in sample(fx,held,reverse):
        _,case,error,values,y = inspect(fx,u,k)
        check(not error,"audit")
        tag = partition(case.keys)
        if tag!="mixed":
            check(not numbers[tag]&{x for x,day in values},"excluded")
        seen,events = decide(case.base,order(case.keys,"date",{}),values.__getitem__,False)
        check(seen==y,"audit parity")
        labels[k] = y,len(events)
        bill["details"] += 1
        bill["status"] += len(values)
    return labels,bill


def audit(rows,terms,h):
    n = len(rows)
    first = first_terms(rows,terms,h)
    served = dict(all=set(range(n)),quarter=set(range(0,n,4)),never=set())
    paths = {k:replay(rows,terms,h,selected) for k,selected in served.items()}
    base = sum(objective(c,g,h) for c,g,count in rows)
    static = {str(w):base-sum(objective(c,g,w) for c,g,count in rows)
              for w in (F(0),F(1,2),F(1))}
    cap = max(terms[i][2]/rows[i][2] for i in range(n))
    low = max(F(0),max(first[i]/rows[i][2] for i in range(n)))
    prices = {}
    for p in PRICES:
        limits = bound(rows,terms,h,p)
        net = {k:gain-p*spent for k,(gain,spent) in paths.items()}
        check(max(net.values())<=limits["upper"],"observed")
        good = sum(terms[i][2]>p*rows[i][2] for i in range(n))
        prices[str(p)] = dict(**limits,**net,positive=good)
    return dict(n=n,cap=cap,low=low,prices=prices,static=static,
                reads={k:int(spent) for k,(gain,spent) in paths.items()})


def join(records):
    def sums(field):
        values = [x[field] for x in records]
        return {key:sum(row[key] for row in values) for key in values[0]}
    best_static = max(sums("static").values())
    result = {}
    for p in PRICES:
        rows = [r["prices"][str(p)] for r in records]
        data = {k:sum(s[k] for s in rows) for k in rows[0]}
        data["static"] = best_static
        data["upper_vs_static"] = data["upper"]-best_static
        data["above_static"] = sum(s["upper"]>max(r["static"].values()) for r,s in zip(records,rows))
        data["possible"] = sum(s["upper"]>0 for s in rows)
        data["profitable_single"] = sum(s["single"]>0 for s in rows)
        result[str(p)] = {k:q(v) if isinstance(v,F) else v for k,v in data.items()}
    return dict(totals=result,reads=sums("reads"),receivers=len(records),tasks=sum(v["n"] for v in records),
                high=q(max(r["cap"] for r in records)),low=q(max(r["low"] for r in records)))


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","timing") and direction in ("0","1"),"arguments")
    def fetch(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    check(prior_lock()==fetch("cells/fit.json")["source"] and read_lock()==fetch("read/source.json"),"prior")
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
                block[key][name,c] = audit(rows,terms,h)
        for key,records in block.items():
            for name,panels in (("all",("full",)),("unseen",("0","1")),("0",("0",)),("1",("1",))):
                view = join([r for (label,c),r in records.items() if label in panels])
                for rate,n in view["reads"].items():
                    check(n==sum(anchor["choice"]["bills"][orientation+"/"+rate+"/"+t].get("status",0)
                                      for t in panels),"billed")
                results[orientation+"/"+key+"/"+name] = view
    costs = dict(audit_ns=perf_counter_ns()-start)
    if stage=="timing":
        return dict(commitment=sha256(encoded(results)).hexdigest(),costs=costs)
    return dict(source=source,training=training,setup=bill,audit=audit_bill,results=results)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
