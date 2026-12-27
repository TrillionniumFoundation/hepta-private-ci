from hashlib import sha256
from pathlib import Path
import sys,json
from prefix import DOMAINS,encoded
from ..direct_repeated.study import check
from ..direct_compose_schema.run import prerequisites as schema_lock
from .parent import profile
from ..direct_compose_wave.run import lock as parent_lock


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","test_byte.py","parent.py","worker.py","compact.py",
         "../../../inputs.json","../../../prefix.py","../direct_compose_schema/run.py",
         "../direct_compose_schema/results.json","../direct_compose_wave/run.py","../direct_compose_wave/source.json","../direct_compose_wave/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(archive):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(parent_lock()==json.loads((HERE.parent/"direct_compose_wave/source.json").read_bytes()),"loop")
    version,docs,control = schema_lock()
    data = json.loads((HERE.parent/"direct_compose_schema/results.json").read_bytes())
    check(data["source"]==version,"schema")
    return dict(source=source,domains={d:profile(archive,d,docs[0][d],docs[1][d],data["domains"][d])
                                        for d in DOMAINS})


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(sys.argv[1])).decode())
