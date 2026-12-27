from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json,sys
from prefix import root,encoded
from ..direct_repeated.study import check,data,serialize,prior
from ..direct_poll_slot.run import lock as slot_lock,inputs,tree_sources,pricing,edge_sources
from ..direct_poll_slot.slot import PROBES
from .transfer import pooled,study,WEAK,SLOT


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","transfer.py","test_shift.py","run.py",
         "../direct_poll_slot/run.py","../direct_poll_slot/results.json","../direct_poll_slot/slot.py",
         "../direct_poll_edge/run.py","../direct_poll_tree/run.py","../direct_poll_unit/run.py",
         "../direct_queue/test_queue.py","../direct_poll_stop/run.py","../direct_repeated/study.py","../direct_repeated/training.json",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    check(stage=="score" and order in ("0","1"),"arguments")
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    previous = json.loads((HERE/"../direct_poll_slot/results.json").read_bytes())
    check(previous["source"]==slot_lock(),"parent")
    for name,program in (("stop",inputs),("tree",tree_sources),("unit",pricing),("edge",edge_sources)):
        check(json.loads((HERE/f"../direct_poll_{name}/results.json").read_bytes())["source"]==program(),"history")
    domain = "airline"
    train,held = (data(archive,domain,v) for v in (True,False))
    old = json.loads((HERE/"../direct_repeated/training.json").read_bytes())["teachers"][domain]
    rates = tuple(map(F,old["rate"]))
    check(rates==prior(train)["rate"],"archived rate")
    panels = pooled(train,held)
    configs = [(name,profile,p) for name in panels for profile,p in (("old",rates),("weak",WEAK))]
    out = dict(source=source,prior=root(previous),slot=SLOT+1,prices=PROBES,panels={})
    for name,profile,p in (configs[::-1] if order=="1" else configs):
        item = study(panels[name],p,order=="1")
        out["panels"][f"{name}/{profile}"] = item
        if name=="original" and profile=="old":
            for mode in ("grid","continuous"):
                for d,row in item[mode]["delays"].items():
                    before = previous["panels"][f"1/{mode}"][str(d)]
                    for field in ("poll","return"):
                        k = before["slots"][field]
                        saved = k["menu"][k["by_release"][SLOT]]
                        check(serialize({a:row[field][a] for a in saved})==saved,"prior slot")
                    check(before["ceiling"]==serialize(row["ceiling"]),"prior limit")
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
