from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_krylov.lock import HERE as SOURCE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,center,costs,models,trace,frozen = prior(*args)
    check(source==json.loads((SOURCE/"source.json").read_text()),"previous source")
    names = ("PLAN.md","metric.py","audit.py","search.py","fit.py","scoring.py","test_prior.py",
             "lock.py","../direct_krylov/lock.py","../direct_krylov/source.json",
             "../direct_secant/observe.py","../../../transfer_domain/freeze.py","../direct_roots/results.json","../direct_roots/frozen.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    return dict(code=code,prior=frozen["stamp"]),training,center,costs,models,trace,frozen


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
