from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_rows.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,models,_ = prior(*args)
    costs = json.loads((PREVIOUS/"results.json").read_text())
    check(source==costs["source"]==json.loads((PREVIOUS/"source.json").read_text()),"source")
    files = ("PLAN.md","wire.py","dyadic.py","solver.py","lock.py","fit.py","scoring.py",
             "test_line.py","../direct_rows/lock.py","../direct_rows/results.json",
             "../direct_shards/results.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}
    return dict(code=code),training,models,costs


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
