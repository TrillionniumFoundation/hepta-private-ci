from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_value.run import lock as value_lock,prior_lock,read_lock
from ..direct_cancel_value.replay import fit
from ..direct_cancel_tail.run import lock as tail_lock
from ..direct_cancel_guard.run import lock as guard_lock
from ..direct_cancel_coin.run import lock as coin_lock
from ..direct_cancel_dual.run import lock as dual_lock
from ..direct_cancel_pair.run import lock as pair_lock
from ..direct_cancel_prefix.run import lock as prefix_lock
from .replay import select,score
import scipy,numpy


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","game.py","optimize.py","replay.py","test_renewal.py",
         "../direct_cancel_prefix/source.json",
         "../direct_cancel_pair/selection.json","../direct_cancel_pair/source.json",
         "../direct_cancel_dual/source.json",
         "../../../inputs.json","../../../prefix.py","../direct_cancel_value/run.py","../direct_cancel_tail/source.json","../direct_cancel_guard/source.json","../direct_cancel_coin/source.json",
         "../direct_cancel_value/fit.json","../direct_cancel_read/source.json","../direct_cancel_cells/fit.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("select","score","timing") and direction in ("0","1"),"arguments")
    check(prefix_lock()==json.loads((HERE.parent/"direct_cancel_prefix/source.json").read_bytes()),"prefix")
    check(pair_lock()==json.loads((HERE.parent/"direct_cancel_pair/source.json").read_bytes()),"pair")
    check(dual_lock()==json.loads((HERE.parent/"direct_cancel_dual/source.json").read_bytes()),"dual")
    check(tail_lock()==json.loads((HERE.parent/"direct_cancel_tail/source.json").read_bytes()),"planner")
    check(guard_lock()==json.loads((HERE.parent/"direct_cancel_guard/source.json").read_bytes()),"guard")
    check(coin_lock()==json.loads((HERE.parent/"direct_cancel_coin/source.json").read_bytes()),"coin")
    model = json.loads((HERE.parent/"direct_cancel_value/fit.json").read_bytes())
    base = json.loads((HERE.parent/"direct_cancel_cells/fit.json").read_bytes())
    check(model["source"]==value_lock() and base["source"]==prior_lock(),"model")
    check(read_lock()==json.loads((HERE.parent/"direct_cancel_read/source.json").read_bytes()),"simulator")
    fx = open_fixture(archive)
    reverse = direction=="1"
    training,numbers = fit(fx,reverse,base["training"])
    check(training==model["training"],"locked training")
    choice,forecasts,costs = select(fx,reverse,training)
    result = dict(source=source,choice=choice,numpy=numpy.__version__,scipy=scipy.__version__)
    if stage=="select":
        return result
    check(result==json.loads((HERE/"selection.json").read_bytes()),"selection")
    if stage=="timing":
        return dict(commitment=choice["commitment"],costs=costs)
    result["evaluation"] = score(fx,reverse,numbers,forecasts)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
