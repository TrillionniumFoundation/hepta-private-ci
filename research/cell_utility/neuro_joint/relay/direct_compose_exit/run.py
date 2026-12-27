from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded
from ..direct_repeated.study import check,serialize
from ..direct_compose_state.simulator import env
from ..direct_compose_rank.run import lock as rank_lock
from .schedule import study


HERE = Path(__file__).resolve().parent
OLD = HERE.parent/"direct_compose_rank"
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_exit.py","force.py","schedule.py",
         "../../../inputs.json","../../../prefix.py","../direct_compose_rank/selection.json",
         "../direct_compose_rank/run.py","../direct_compose_rank/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage in ("select","score") and order in ("0","1"),"arguments")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    selection = (OLD/"selection.json").read_bytes()
    old = json.loads(selection)
    check(old["source"]==rank_lock(),"ranking implementation")
    reverse = order=="1"
    training = stage=="select"
    out = dict(source=source,domains={})
    if not training:
        prior = json.loads((OLD/"results.json").read_bytes())
        check(prior["selection"]==sha256(selection).hexdigest(),"old scores")
        frozen = (HERE/"selection.json").read_bytes()
        plans = json.loads(frozen)
        check(plans["source"]==source,"earlier orders")
        out["selection"] = sha256(frozen).hexdigest()
    for d in (DOMAINS[::-1] if reverse else DOMAINS):
        engine = env(archive,d)
        initial = engine.initial()
        data = old["domains"][d]
        if training:
            plan = study(archive,d,engine,data,True,reverse)
            out["domains"][d] = plan
        else:
            scores = prior["domains"][d]["all"]["success"]
            out["domains"][d] = study(archive,d,engine,data,False,reverse,plans["domains"][d],scores)
        check(initial==engine.initial(),"base")
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
