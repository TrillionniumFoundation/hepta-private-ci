from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import root,encoded
from ..direct_repeated.study import data,check,serialize
from ..direct_poll_stop.run import lock as inputs
from ..direct_poll_tree.run import lock as tree_sources
from ..direct_poll_unit.run import lock as pricing
from .series import prepare,pair,edge_run


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_edge.py","bridge.py","series.py",
         "../direct_poll_tree/run.py","../direct_poll_unit/run.py","../direct_poll_unit/results.json",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    reverse = order=="1"
    check(order in ("0","1") and stage=="score","arguments")
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    old = json.loads((HERE/"../direct_poll_unit/results.json").read_bytes())
    check(old["source"]==pricing(),"price chain")
    check(json.loads((HERE/"../direct_poll_tree/results.json").read_bytes())["source"]==tree_sources(),"tree chain")
    check(json.loads((HERE/"../direct_poll_stop/decisions.json").read_bytes())["source"]==inputs(),"data chain")
    d = "airline"
    raw = json.loads((HERE/"../direct_repeated/training.json").read_bytes())["teachers"][d]
    rates = tuple(map(F,raw["rate"]))
    tasks = data(archive,d,False)
    keys = sorted(tasks)
    check(len(keys)==17,"held")
    groups = {}
    out = dict(source=source,prior=root(old),split=[],panels={})
    for i in (0,1):
        batch = {k:tasks[k] for k in keys[i::2]}
        groups[i] = prepare(batch,rates)
        out["split"].append(dict(count=len(batch),keys=root(sorted(batch)),intervals=len(groups[i]["ends"])))
    for i in ((1,0) if reverse else (0,1)):
        a,b = groups[i],groups[1-i]
        for mode in ("grid","continuous"):
            cases = pair(a,b,mode)
            out["panels"][f"{i}/{mode}"] = edge_run(cases,a["times"],b["times"],reverse)
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
