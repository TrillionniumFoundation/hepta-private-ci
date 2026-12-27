from hashlib import sha256
from pathlib import Path
import json,sys,zlib
from prefix import DOMAINS,encoded
from ..direct_repeated.study import check,serialize
from ..direct_compose_state.simulator import env
from ..direct_compose_rank.run import lock as rank_lock
from ..direct_compose_exit.run import lock as exit_lock
from ..direct_compose_needed.run import lock as needed_lock
from .panel import evaluate


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_patch.py","codec.py","panel.py","timing.py",
         "../../../inputs.json","../../../prefix.py","../direct_compose_needed/run.py",
         "../direct_compose_needed/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def prerequisites():
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    docs = []
    for folder,kind,fn in (("rank","selection",rank_lock),("exit","selection",exit_lock),
                           ("needed","results",needed_lock)):
        doc = json.loads((HERE.parent/("direct_compose_"+folder)/(kind+".json")).read_bytes())
        check(doc["source"]==fn(),"dependency")
        docs.append(doc["domains"])
    return source,docs


def run(stage,archive,order):
    check(stage=="score" and order in ("0","1"),"arguments")
    source,docs = prerequisites()
    reverse = order=="1"
    out = dict(source=source,domains={},zlib=zlib.ZLIB_RUNTIME_VERSION)
    for d in (DOMAINS[::-1] if reverse else DOMAINS):
        engine = env(archive,d)
        initial = engine.initial()
        out["domains"][d] = evaluate(archive,d,engine,*(v[d] for v in docs),reverse)
        check(initial==engine.initial(),"base")
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
