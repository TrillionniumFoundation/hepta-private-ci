from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import root,encoded
from ..direct_repeated.study import data,check,serialize
from ..direct_poll_edge.run import lock as edge_sources,inputs,tree_sources,pricing
from ..direct_poll_edge.series import prepare,pair
from ..direct_poll_edge.bridge import DELAYS
from .slot import run_side,deterministic,PROBES


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","slot.py","test_slot.py",
         "../direct_poll_edge/run.py","../direct_poll_edge/results.json",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    reverse = order=="1"
    check(order in ("0","1") and stage=="score","arguments")
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    old = json.loads((HERE/"../direct_poll_edge/results.json").read_bytes())
    check(old["source"]==edge_sources(),"edge")
    for name,program in (("stop",inputs),("tree",tree_sources),("unit",pricing)):
        check(json.loads((HERE/f"../direct_poll_{name}/results.json").read_bytes())["source"]==program(),"history")
    d = "airline"
    raw = json.loads((HERE/"../direct_repeated/training.json").read_bytes())["teachers"][d]
    rates = tuple(map(F,raw["rate"]))
    tasks = data(archive,d,False)
    keys = sorted(tasks)
    groups = {}
    out = dict(source=source,prior=root(old),prices=PROBES,counts=[],panels={})
    for i in (0,1):
        batch = {k:tasks[k] for k in keys[i::2]}
        check(root(sorted(batch))==old["split"][i]["keys"],"fixed peers")
        g = groups[i] = prepare(batch,rates)
        out["counts"].append(deterministic((g["continuous"],g["grid"]),len(g["times"])))
    for i in ((1,0) if reverse else (0,1)):
        a,b = groups[i],groups[1-i]
        for mode in ("grid","continuous"):
            key = f"{i}/{mode}"
            cases = pair(a,b,mode)
            prior = old["panels"][key]
            out["panels"][key] = {d:run_side(cases,a["times"],b["times"],d,prior,reverse)
                                  for d in (DELAYS[::-1] if reverse else DELAYS)}
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
