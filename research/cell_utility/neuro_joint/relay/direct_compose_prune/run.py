from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded
from ..direct_repeated.study import check,serialize
from ..direct_compose_state.simulator import env
from ..direct_compose_rank.run import lock as rank_lock
from .dedup import candidates,choose
from .evaluate import audit


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_prune.py","dedup.py","evaluate.py",
         "../../../inputs.json","../../../prefix.py","../direct_compose_rank/selection.json",
         "../direct_compose_rank/run.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage in ("select","score") and order in ("0","1"),"arguments")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    old = json.loads((HERE/"../direct_compose_rank/selection.json").read_bytes())
    check(old["source"]==rank_lock(),"ranking implementation")
    reverse = order=="1"
    out = dict(source=source,domains={})
    pending = {}
    for d in (DOMAINS[::-1] if reverse else DOMAINS):
        engine = env(archive,d)
        initial = engine.initial()
        rows = candidates(archive,d,engine,reverse)
        receipt,record = choose(old["domains"][d],rows,engine)
        check(initial==engine.initial(),"initial")
        out["domains"][d] = receipt
        pending[d] = rows,record
    if stage=="select":
        return serialize(out)
    frozen = (HERE/"selection.json").read_bytes()
    check(json.loads(frozen)==serialize(out),"selection")
    result = dict(source=source,selection=sha256(frozen).hexdigest(),domains={})
    for d,(rows,record) in pending.items():
        result["domains"][d] = audit(archive,d,env(archive,d),rows,record,reverse)
    return serialize(result)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
