"""Check the matched trial's fitted arrays and bind the online experiment."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..fit import stamp
from ..model import check
from ..teacher_transfer.lock import HERE as TEACHER,freeze


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher):
    old,_,saved,constants = freeze(relay,reduction,compact)
    prior = json.loads((TEACHER/"frozen.json").read_text())
    check(prior["source"]==old==json.loads((TEACHER/"source.json").read_text()),"prior")
    with np.load(Path(teacher)/"updates.npz",allow_pickle=False) as f:
        data = {k:f[k] for k in f.files}
    check(prior["stamp"]==stamp(data),"trial")
    paths = ("PLAN.md","lock.py","mix.py","fit.py","scoring.py","test_mix.py",
             "../teacher_transfer/frozen.json","../teacher_transfer/results.json")
    hashes = {name:sha256((HERE/name).read_bytes()).hexdigest() for name in paths}
    return dict(program=hashes,previous=prior["stamp"]),saved,constants,prior,data


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
