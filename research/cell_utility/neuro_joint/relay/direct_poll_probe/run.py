from pathlib import Path
from hashlib import sha256
import sys,json
from prefix import root,encoded
from ..direct_repeated.study import check,data,prior,serialize
from ..direct_poll_floor.run import lock as floor_lock,joint_lock,shift_lock,slot_lock,edge_sources,inputs,tree_sources,pricing
from ..direct_poll_shift.transfer import pooled
from .logs import study,PRICE
from .evidence import RISKS


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_probe.py","logs.py","evidence.py",
         "../direct_poll_floor/results.json","../direct_poll_floor/run.py","../direct_poll_floor/compact.py",
         "../direct_poll_floor/simplex.py","../direct_poll_floor/receiver.py",
         "../direct_poll_joint/run.py","../direct_poll_shift/run.py","../direct_poll_slot/run.py",
         "../direct_poll_edge/run.py","../direct_poll_tree/run.py","../direct_poll_unit/run.py",
         "../direct_poll_stop/run.py","../direct_repeated/study.py","../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    check(order in ("0","1") and stage=="score","arguments")
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    old = json.loads((HERE/"../direct_poll_floor/results.json").read_bytes())
    check(old["source"]==floor_lock() and old["price"]==PRICE,"floor")
    for name,program in (("stop",inputs),("tree",tree_sources),("unit",pricing),("edge",edge_sources),
                         ("slot",slot_lock),("shift",shift_lock),("joint",joint_lock)):
        check(json.loads((HERE/f"../direct_poll_{name}/results.json").read_bytes())["source"]==program(),"history")
    train,held = (data(archive,"airline",v) for v in (True,False))
    pair = pooled(train,held)["original"]
    row = old["panels"]["original/old"]
    out = study(pair,prior(train)["rate"],row,order=="1")
    return serialize(dict(source=source,prior=root(old),price=PRICE,risks=RISKS,**out))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
