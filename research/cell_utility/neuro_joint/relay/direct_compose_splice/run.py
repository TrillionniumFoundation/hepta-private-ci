from hashlib import sha256
from pathlib import Path
import json,sys
import pydantic
from prefix import DOMAINS,encoded
from ..direct_repeated.study import check,serialize
from .groups import study
from ..direct_compose_state.simulator import env,PINS,COMMIT


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_splice.py","groups.py","search.py",
         "../direct_compose_state/replay.py","../direct_compose_state/simulator.py",
         "../../../inputs.json","../../../prefix.py","../direct_repeated/study.py","../direct_compose_parts/parts.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    check(stage=="score" and order in ("0","1"),"arguments")
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    reverse = order=="1"
    out = dict(source=source,pydantic=pydantic.__version__,commit=COMMIT,methods=PINS,domains={})
    for d in (DOMAINS[::-1] if reverse else DOMAINS):
        out["domains"][d] = study(archive,d,env(archive,d),reverse)
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
