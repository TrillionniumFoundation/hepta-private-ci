from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
from math import comb
from collections import Counter
from time import perf_counter_ns
import json,sys,zlib
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_read.task import account_split
from ..direct_cancel_read.replay import sample,inspect
from ..direct_cancel_cells.model import category
from ..direct_cancel_graph.edges import CELLS,merge,owner
from ..direct_cancel_graph.replay import allowed,PANELS
from ..direct_cancel_graph.run import lock as graph_lock,prior_lock,read_lock
from .codec import FORMATS,summarize,union,star


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","codec.py","test_union.py",
         "../direct_cancel_graph/results.json","../direct_cancel_graph/fit.json",
         "../../../inputs.json","../../../prefix.py","../direct_cancel_read/source.json",
         "../direct_cancel_cells/fit.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def lower_bits(N,k):
    check(0<=k<=N,"scope")
    return (comb(N,k)-1).bit_length()


def reconstruct(fx,reverse,baseline):
    train,_ = account_split(fx.accounts)
    collection = {k:[{} for _ in CELLS] for k in PANELS}
    records = sample(fx,train,reverse)
    reads = 0
    for k,u in records:
        _,_,problem,values,_ = inspect(fx,u,k)
        check(not problem,"training")
        reads += len(values)
        for x,v in values.items():
            for name,rows in collection.items():
                if allowed(x,name):
                    union(rows[owner(u)],{x:category(v)})
    check(len(records)==baseline["details"] and reads==baseline["status"],"fit budget")
    return collection


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","timing") and direction in ("0","1"),"arguments")
    previous = json.loads((HERE.parent/"direct_cancel_cells/fit.json").read_bytes())
    check(previous["source"]==prior_lock(),"model")
    check(read_lock()==json.loads((HERE.parent/"direct_cancel_read/source.json").read_bytes()),"simulator")
    obj = json.loads((HERE.parent/"direct_cancel_graph/results.json").read_bytes())
    fit = json.loads((HERE.parent/"direct_cancel_graph/fit.json").read_bytes())
    check(fit["source"]==graph_lock() and all(obj[k]==v for k,v in fit.items()),"prior statistics")
    fx = open_fixture(archive)
    collection = reconstruct(fx,direction=="1",fit["training"])
    results,timing = {},{k:Counter() for k in FORMATS}
    for name,rows in collection.items():
        baseline = obj["training"]["panels"][name]
        tables = list(map(summarize,rows))
        check(encoded(tables)==encoded(baseline["trained"]),"sender counts")
        report = obj["evaluation"]["panels"]["all" if name=="full" else "unseen"+name]
        metrics = report["metrics"]
        benefit = F((metrics["dense"]["loss"]-metrics["central"]["loss"])*report["tasks"],10**12)
        trial = {}
        for index in CELLS:
            root = (index+int(direction))%8
            for j in range(len(FORMATS)):
                fmt = FORMATS[(index+j+int(direction))%len(FORMATS)]
                start = perf_counter_ns()
                answer,cost,times = star(rows,root,fmt)
                times["total_ns"] += perf_counter_ns()-start
                timing[fmt].update(times)
                check(encoded(answer)==encoded(merge(tables) if fmt=="counts" else baseline["central"]),"parity")
                delta = cost["bytes"]-644
                cost.update(delta=delta,cap=str(benefit/delta) if delta>0 and benefit>0 else None)
                trial.setdefault(fmt,{})[str(root)] = cost
        results[name] = dict(gain_rounded=str(benefit),tasks=report["tasks"],methods=trial)
    if stage=="timing":
        return dict(costs=timing,commitment=sha256(encoded(results)).hexdigest())
    return dict(source=source,zlib=zlib.ZLIB_RUNTIME_VERSION,results=results,
                sample_bits={str(k):lower_bits(9000,k) for k in (50,100,200,400,500)})


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
