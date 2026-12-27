from pathlib import Path
from hashlib import sha256
import json,sys
from fractions import Fraction as F
from prefix import root,encoded
from ..direct_poll_joint.run import lock as joint_lock,shift_lock,slot_lock,edge_sources,inputs,tree_sources,pricing
from ..direct_poll_shift.transfer import pooled,WEAK
from ..direct_repeated.study import check,data,prior,serialize
from .receiver import experiment,PRICE


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","receiver.py","test_floor.py","simplex.py","compact.py",
         "../direct_poll_joint/run.py","../direct_poll_joint/results.json","../direct_poll_joint/coupling.py",
         "../direct_poll_shift/run.py","../direct_poll_shift/results.json","../direct_poll_shift/transfer.py",
         "../direct_poll_slot/run.py","../direct_poll_edge/run.py","../direct_poll_tree/run.py",
         "../direct_poll_unit/run.py","../direct_poll_stop/run.py","../direct_repeated/study.py",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    check(order in ("0","1") and stage=="score","arguments")
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    previous = json.loads((HERE/"../direct_poll_joint/results.json").read_bytes())
    old = json.loads((HERE/"../direct_poll_shift/results.json").read_bytes())
    check(previous["source"]==joint_lock() and previous["prior"]==root(old),"joint laws")
    check(old["source"]==shift_lock() and F(old["prices"][-1])==PRICE,"shift")
    for name,program in (("stop",inputs),("tree",tree_sources),("unit",pricing),("edge",edge_sources),
                         ("slot",slot_lock)):
        check(json.loads((HERE/f"../direct_poll_{name}/results.json").read_bytes())["source"]==program(),"history")
    train,held = (data(archive,"airline",v) for v in (True,False))
    pairs = pooled(train,held)
    rates = prior(train)["rate"]
    out = dict(source=source,prior=root(previous),price=PRICE,panels={})
    for name in sorted(old["panels"],reverse=order=="1"):
        subset,profile = name.split("/")
        row = old["panels"][name]
        used = WEAK if profile=="weak" else rates
        check(serialize(used)==row["rates"],"same priors")
        out["panels"][name] = experiment(pairs[subset],used,previous["panels"][name],order=="1")
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
