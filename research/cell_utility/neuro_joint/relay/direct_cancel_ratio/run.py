from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_value.replay import fit
from ..direct_cancel_value.run import lock as value_lock,prior_lock,read_lock
from ..direct_cancel_delivery.run import lock as delivery_lock
from ..direct_cancel_delivery.replay import select as reproduce
from ..direct_cancel_gate.run import lock as gate_lock
from ..direct_cancel_dual.run import lock as dual_lock
from ..direct_cancel_coin.run import lock as coin_lock
from ..direct_cancel_guard.run import lock as guard_lock
from ..direct_cancel_tail.run import lock as tail_lock
from ..direct_cancel_exact.run import lock as exact_lock
from .bench import verify

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","compare.py","test_ratio.py","bench.py","run.py",
         "native.py","request.c","request.hepta","../direct_cancel_exact/source.json",
         "../../../inputs.json","../../../prefix.py","../direct_cancel_delivery/selection.json",
         "../direct_cancel_delivery/source.json","../direct_cancel_value/fit.json","../direct_cancel_cells/fit.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("score","timing") and direction in ("0","1"),"arguments")
    for name,fn in (("exact",exact_lock),("read",read_lock),("tail",tail_lock),("guard",guard_lock),("coin",coin_lock),
                    ("dual",dual_lock),("gate",gate_lock),("delivery",delivery_lock)):
        check(fn()==json.loads((HERE.parent/("direct_cancel_"+name)/"source.json").read_bytes()),name)
    model = json.loads((HERE.parent/"direct_cancel_value/fit.json").read_bytes())
    base = json.loads((HERE.parent/"direct_cancel_cells/fit.json").read_bytes())
    check(model["source"]==value_lock() and base["source"]==prior_lock(),"model")
    fx = open_fixture(archive)
    reverse = direction=="1"
    training,numbers = fit(fx,reverse,base["training"])
    check(training==model["training"],"training")
    choice,data,_ = reproduce(fx,reverse,training)
    prior = json.loads((HERE.parent/"direct_cancel_delivery/selection.json").read_bytes())
    check(choice==prior["choice"],"predecessor")
    report,costs = verify(data)
    if stage=="timing":
        return dict(commitment=report["commitment"],costs=costs)
    return dict(source=source,prior=choice["commitment"],evaluation=report)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
