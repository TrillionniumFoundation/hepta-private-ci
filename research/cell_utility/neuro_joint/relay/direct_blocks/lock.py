from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..direct_pcg.lock import HERE as PRIOR,bind as previous
from ..fit import stamp
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher,stack,direct,pcg):
    old,prior,reference,center = previous(relay,reduction,compact,teacher,stack,direct)
    frozen = json.loads((PRIOR/"frozen.json").read_text())
    check(old==frozen["source"]==json.loads((PRIOR/"source.json").read_text()),"prior")
    with np.load(Path(pcg)/"pcg.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==frozen["stamp"],"controls")
    names = ("PLAN.md","certificate.py","wire.py","solver.py","lock.py","fit.py","scoring.py",
             "test_blocks.py","../direct_pcg/lock.py","../direct_pcg/frozen.json","../direct_pcg/results.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    return dict(code=code,reference=frozen["stamp"]),prior,reference,center,models


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
