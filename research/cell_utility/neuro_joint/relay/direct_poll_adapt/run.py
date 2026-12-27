from pathlib import Path
from hashlib import sha256
import sys,json
from prefix import root,encoded
from ..direct_repeated.study import check,data,prior,serialize
from ..direct_poll_floor.run import lock as floor_lock,joint_lock,shift_lock,slot_lock,edge_sources,inputs,tree_sources,pricing
from ..direct_poll_shift.transfer import pooled
from ..direct_poll_probe.run import lock as probe_lock
from ..direct_poll_cover.run import lock as cover_lock
from ..direct_poll_trade.run import lock as trade_lock
from ..direct_poll_sequence.run import lock as sequence_lock
from .channels import recover,PRICE
from .count import design


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_adapt.py","channels.py","count.py","../direct_poll_trade/run.py",
         "../direct_poll_sequence/results.json","../direct_poll_sequence/run.py","../direct_poll_trade/results.json","../direct_poll_cover/audit.py","../direct_poll_cover/run.py","../direct_poll_cover/results.json","../direct_poll_probe/run.py","../direct_poll_probe/results.json",
         "../direct_poll_probe/logs.py","../direct_poll_probe/evidence.py",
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
    previous = json.loads((HERE/"../direct_poll_probe/results.json").read_bytes())
    cover = json.loads((HERE/"../direct_poll_cover/results.json").read_bytes())
    check(cover["source"]==cover_lock() and cover["prior"]==root(previous),"cover")
    old = json.loads((HERE/"../direct_poll_floor/results.json").read_bytes())
    check(previous["source"]==probe_lock() and previous["prior"]==root(old),"probe record")
    check(old["source"]==floor_lock() and old["price"]==PRICE,"floor")
    for name,program in (("stop",inputs),("tree",tree_sources),("unit",pricing),("edge",edge_sources),
                         ("slot",slot_lock),("shift",shift_lock),("joint",joint_lock)):
        check(json.loads((HERE/f"../direct_poll_{name}/results.json").read_bytes())["source"]==program(),"history")
    trade = json.loads((HERE/"../direct_poll_trade/results.json").read_bytes())
    sequence = json.loads((HERE/"../direct_poll_sequence/results.json").read_bytes())
    check(trade["source"]==trade_lock() and trade["prior"]==root(cover),"trade")
    check(sequence["source"]==sequence_lock() and sequence["prior"]==root(trade),"sequence")
    train,held = (data(archive,"airline",v) for v in (True,False))
    pair = pooled(train,held)["original"]
    channels = recover(pair,prior(train)["rate"],previous,order=="1")
    out = design(sequence) if all(v["match"] for v in channels.values()) else None
    return serialize(dict(source=source,prior=root(sequence),price=PRICE,channels=channels,cases=out))


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
