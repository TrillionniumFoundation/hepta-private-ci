from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_krylov.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,*data = prior(*args)
    check(source==json.loads((PREVIOUS/"source.json").read_text()),"binding")
    files = ("PLAN.md","wire.py","bound.py","search.py","lock.py","fit.py","scoring.py",
             "test_envelope.py","../direct_krylov/lock.py","../direct_roots/results.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}
    return dict(code=code,prior=source["prior"]),*data


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
