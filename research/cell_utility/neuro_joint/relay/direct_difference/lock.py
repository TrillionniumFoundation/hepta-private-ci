from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prefix import root
from ..direct_secant.lock import HERE as SOURCE,bind as prior
from ..fit import stamp
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,center,costs,*_ = prior(*args[:-1])
    frozen = json.loads((SOURCE/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((SOURCE/"source.json").read_text()),"source")
    folder = Path(args[-1])
    with np.load(folder/"secant.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    logs = json.loads((folder/"trace.json").read_text())
    check(stamp(models)==frozen["stamp"] and root(logs)==frozen["trace"],"previous")
    names = ("PLAN.md","difference.py","audit.py","search.py","lock.py","fit.py","scoring.py",
             "test_difference.py","../direct_secant/lock.py","../direct_secant/frozen.json",
             "../direct_secant/results.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    return dict(code=code,prior=frozen["stamp"]),training,center,costs,models,logs["steps"],frozen


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
