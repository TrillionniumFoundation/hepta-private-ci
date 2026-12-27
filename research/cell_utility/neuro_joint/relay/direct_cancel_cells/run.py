from hashlib import sha256
from pathlib import Path
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.run import lock as prior_lock
from ..direct_cancel_read.tools import open_fixture
from .replay import fit,select,evaluate


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","model.py","replay.py","test_cells.py",
         "../../../inputs.json","../../../prefix.py","../direct_cancel_read/run.py",
         "../direct_cancel_read/fit.json","../direct_cancel_read/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("fit","select","score") and direction in ("0","1"),"arguments")
    previous = json.loads((HERE.parent/"direct_cancel_read/fit.json").read_bytes())
    check(previous["source"]==prior_lock(),"simulator")
    fx = open_fixture(archive)
    reverse = direction=="1"
    training,known = fit(fx,reverse,previous["model"])
    result = dict(source=source,training=training)
    if stage=="fit":
        return result
    check(result==json.loads((HERE/"fit.json").read_bytes()),"training")
    result["choice"],observations = select(fx,reverse,training)
    if stage=="select":
        return result
    check(result==json.loads((HERE/"selection.json").read_bytes()),"forecasts")
    result["evaluation"] = evaluate(fx,reverse,known,observations)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
