from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import root
from ..direct_roots.lock import HERE as PREVIOUS,bind as prior
from ..fit import stamp
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher,stack,direct,pcg,line,roots):
    source,training,center,costs,_,_ = prior(relay,reduction,compact,teacher,stack,direct,pcg,line)
    frozen = json.loads((PREVIOUS/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((PREVIOUS/"source.json").read_text()),"source")
    with np.load(Path(roots)/"roots.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    trace = json.loads((Path(roots)/"trace.json").read_text())
    check(stamp(models)==frozen["stamp"] and root(trace)==frozen["trace"],"trajectories")
    files = ("PLAN.md","wire.py","solver.py","lock.py","fit.py","scoring.py","test_krylov.py",
             "../direct_roots/lock.py","../direct_roots/frozen.json","../direct_span/frozen.json",
             "../direct_span/results.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}
    return dict(code=code,prior=frozen["stamp"]),training,center,costs,models,trace,frozen


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
