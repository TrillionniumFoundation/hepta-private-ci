from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from .tools import open_fixture,COMMIT,POLICY
from .replay import fit,score


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","tools.py","task.py","replay.py","test_cancel.py",
         "../../../inputs.json","../../../prefix.py","../direct_repeated/study.py",
         "../direct_compose_state/simulator.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("fit","score") and direction in ("0","1"),"arguments")
    fx = open_fixture(archive)
    reverse = direction=="1"
    model,known = fit(fx,reverse)
    result = dict(source=source,commit=COMMIT,policy=POLICY,model=model)
    if stage=="score":
        check(result==json.loads((HERE/"fit.json").read_bytes()),"training lock")
        result["evaluation"] = score(fx,reverse,model,known)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
