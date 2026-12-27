from hashlib import sha256
from pathlib import Path
import json,sys
from time import perf_counter_ns as now
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_graph.run import lock as graph_lock
from ..direct_cancel_cuts.run import lock as cuts_lock
from ..direct_cancel_branch.run import lock as branch_lock
from .lottery import train,evaluate


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","game.py","lottery.py","test_mix.py",
         "../direct_cancel_branch/fit.json","../direct_cancel_branch/source.json",
         "../direct_cancel_cuts/results.json","../direct_cancel_cuts/source.json",
         "../direct_cancel_graph/fit.json","../direct_cancel_read/source.json",
         "../../../prefix.py","../../../inputs.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def prior(key):
    return json.loads((HERE.parent/("direct_cancel_"+key)).read_bytes())


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("fit","score","timing") and direction in ("0","1"),"arguments")
    check(read_lock()==prior("read/source.json"),"simulator")
    baseline = prior("graph/fit.json")
    old = prior("branch/fit.json")
    check(graph_lock()==baseline["source"] and branch_lock()==old["source"],"prior fit")
    fx = open_fixture(archive)
    start = now()
    training = train(fx,direction=="1",baseline["training"],old["learned"])
    elapsed = now()-start
    result = dict(source=source,training=training)
    if stage=="fit":
        return result
    check(encoded(result)+b"\n"==(HERE/"fit.json").read_bytes(),"trained policy")
    ref = prior("cuts/results.json")
    check(cuts_lock()==ref["source"],"held outcomes")
    start = now()
    result["held"] = evaluate(training,old["learned"],ref["evaluation"]["panels"])
    evaluation = now()-start
    if stage=="timing":
        return dict(commitment=sha256(encoded(result)).hexdigest(),costs=dict(train_ns=elapsed,evaluation_ns=evaluation))
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())