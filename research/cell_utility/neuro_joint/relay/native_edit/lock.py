"""Freeze prior fitted controls and implementation before learning."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import scipy

from ..fit import stamp
from ..model import check
from ..reduction.edit.fit import inputs
from ..reduction.edit.compact.fit import HERE as PRIOR,signature
from .native import HERE,FLAGS


def bind(relay,reduction,compact):
    original,saved,constants = inputs(relay,reduction)
    prior = json.loads((PRIOR/"frozen.json").read_text())
    check(prior["program"]==signature(),"previous program")
    with np.load(Path(compact)/"updates.npz",allow_pickle=False) as source:
        previous = {k:source[k] for k in source.files}
    check(prior["stamp"]==stamp(previous),"prior full controls")
    names = ("PLAN.md","lock.py","kernels.c","native.py","update.py","fit.py","scoring.py",
             "../model.py","../fit.py","../scoring.py","../reduction/tree.py",
             "../reduction/edit/adapt.py","../reduction/edit/compact/update.py",
             "../reduction/edit/compact/frozen.json","../reduction/edit/compact/results.json")
    program = {name:sha256((HERE/name).read_bytes()).hexdigest() for name in names}
    compiler = subprocess.check_output(["gcc","-dumpfullversion"],text=True).strip()
    target = subprocess.check_output(["gcc","-dumpmachine"],text=True).strip()
    lock = dict(program=program,gcc=compiler,target=target,flags=list(FLAGS),numpy=np.__version__,
                scipy=scipy.__version__,previous=prior["stamp"],original=original["archive"])
    return lock,original,saved,constants,previous


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
