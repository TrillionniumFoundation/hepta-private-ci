from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import root,encoded
from ..direct_repeated.study import data,check,serialize
from ..direct_poll_stop.policy import partition,BUDGETS
from ..direct_poll_stop.measure import snapshot
from ..direct_poll_stop.run import lock as locked
from .profiles import worlds,optimize


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_tree.py","optimize.py","profiles.py",
         "../direct_poll_stop/run.py","../direct_poll_stop/training.json",
         "../direct_poll_stop/decisions.json","../direct_poll_stop/results.json",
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
    scores = load("results")
    check(old["source"]==locked() and old["training"]==root(fit) and scores["prior"]==root(old),"prior")
    d = "airline"
    raw = json.loads((HERE/"../direct_repeated/training.json").read_bytes())["teachers"][d]
    rates = tuple(map(F,raw["rate"]))
    tasks = data(archive,d,False)
    traces,loss = partition(tasks,rates)
    check(all(old[k]==serialize(v) for k,v in snapshot(traces,loss,fit,reverse).items()),"historical choices")
    result = dict(source=source,prior=root(scores),panels={})
    for budget in BUDGETS[::-1] if reverse else BUDGETS:
        for measure in ("grid","continuous"):
            discrete = measure=="grid"
            profiles,support = worlds(tasks,rates,traces,loss,budget=="guard",discrete)
            panel = optimize(profiles,support,fit,budget,reverse)
            for price,entry in panel["prices"].items():
                row = scores["reports"][f"pooled/{budget}/{price}/fixed"]
                if discrete:
                    check(entry["training"]*5==row["zero"]["sum_grid"] and
                          (entry["omniscient"]-entry["training"])*5==row["oracle"]["sum_grid"],"historical grid")
                else:
                    check(entry["records"]["None"]["mean"]>=entry["training"],"upper bound")
            result["panels"][budget+"/"+measure] = panel
            del profiles,support
    return serialize(result)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
