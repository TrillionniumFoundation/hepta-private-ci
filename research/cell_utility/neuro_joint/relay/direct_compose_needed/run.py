from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded
from ..direct_repeated.study import check,serialize
from ..direct_compose_state.simulator import env
from ..direct_compose_rank.run import lock as rank_lock
from ..direct_compose_exit.run import lock as prior_lock
from .replay import study


HERE = Path(__file__).resolve().parent
PRE = HERE.parent/"direct_compose_exit"
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_needed.py","request.py","replay.py",
         "../../../inputs.json","../../../prefix.py","../direct_compose_exit/run.py",
         "../direct_compose_exit/selection.json","../direct_compose_exit/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage=="score" and order in ("0","1"),"arguments")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    selection = (PRE/"selection.json").read_bytes()
    pre = json.loads(selection)
    report = json.loads((PRE/"results.json").read_bytes())
    old = json.loads((HERE.parent/"direct_compose_rank"/"selection.json").read_bytes())
    check(old["source"]==rank_lock(),"ranking")
    check(pre["source"]==report["source"]==prior_lock(),"activation")
    check(report["selection"]==sha256(selection).hexdigest(),"fitted")
    reverse = order=="1"
    out = dict(source=source,domains={})
    for d in (DOMAINS[::-1] if reverse else DOMAINS):
        engine = env(archive,d)
        initial = engine.initial()
        out["domains"][d] = study(archive,d,engine,old["domains"][d],pre["domains"][d],report["domains"][d],reverse)
        check(initial==engine.initial(),"base")
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
