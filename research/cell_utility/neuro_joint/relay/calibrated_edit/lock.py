"""Freeze fresh split, operators and scoring before fitting."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import numpy as np
import scipy

from ..model import check
from ..native_edit.native import HERE as NATIVE,FLAGS


HERE = Path(__file__).parent


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def bind():
    prior = json.loads((NATIVE/"source.json").read_text())
    check(all(digest(NATIVE/k)==v for k,v in prior["program"].items()),"prior source")
    names = ("PLAN.md","lock.py","update.py","fit.py","scoring.py","../native_edit/source.json",
             "../corpus.py","../reduction/scoring.py","../reduction/fit.py","../reduction/tree.py")
    return dict(program={k:digest(HERE/k) for k in names},flags=list(FLAGS),
                numpy=np.__version__,scipy=scipy.__version__,
                gcc=subprocess.check_output(["gcc","-dumpfullversion"],text=True).strip())


if __name__=="__main__":
    print(json.dumps(bind(),indent=1,sort_keys=True))
