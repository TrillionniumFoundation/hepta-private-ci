from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import DOMAINS,encoded
from ..direct_repeated.study import check,serialize
from .parts import read_domain,report


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_parts.py","parts.py",
         "../../../inputs.json","../../../prefix.py","../direct_repeated/study.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,order):
    source = lock()
    check(stage=="score" and order in ("0","1"),"arguments")
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    reverse = order=="1"
    out = dict(source=source,domains={})
    for d in (DOMAINS[::-1] if reverse else DOMAINS):
        block = read_domain(archive,d,reverse)
        train,held = block["keys"]
        check(not set(train)&set(held),"task partition")
        out["domains"][d] = dict(config=block["configs"],summary=block["summary"],
            train=report(block,train,reverse),held=report(block,held,reverse))
    return serialize(out)


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
