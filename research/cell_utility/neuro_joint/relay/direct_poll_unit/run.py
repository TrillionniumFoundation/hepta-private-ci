from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import root,encoded
from ..direct_repeated.study import data,check,serialize
from ..direct_poll_stop.policy import partition,BUDGETS
from ..direct_poll_stop.measure import snapshot
from ..direct_poll_stop.run import lock as inputs
from ..direct_poll_tree.run import lock as locked
from ..direct_poll_tree.profiles import worlds
from .hull import analyze


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_unit.py","hull.py",
         "../direct_poll_tree/run.py","../direct_poll_tree/results.json",
         "../../../inputs.json","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    reverse = order=="1"
    check(order in ("0","1") and stage=="score","arguments")
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    def load(name):
        return json.loads((HERE/("../direct_poll_stop/"+name+".json")).read_bytes())
    fit = load("training")
    old = load("decisions")
    tree = json.loads((HERE/"../direct_poll_tree/results.json").read_bytes())
    check(old["source"]==inputs() and tree["source"]==locked(),"prior programs")
    d = "airline"
    raw = json.loads((HERE/"../direct_repeated/training.json").read_bytes())["teachers"][d]
    rates = tuple(map(F,raw["rate"]))
    tasks = data(archive,d,False)
    traces,loss = partition(tasks,rates)
    check(all(old[k]==serialize(v) for k,v in snapshot(traces,loss,fit,reverse).items()),"original decisions")
    output = dict(source=source,prior=root(tree),panels={})
    for budget in BUDGETS[::-1] if reverse else BUDGETS:
        for measure in ("grid","continuous"):
            a,b = worlds(tasks,rates,traces,loss,budget=="guard",measure=="grid")
            name = budget+"/"+measure
            output["panels"][name] = analyze(a,b,tree["panels"][name],reverse)
            del a,b
    return serialize(output)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
