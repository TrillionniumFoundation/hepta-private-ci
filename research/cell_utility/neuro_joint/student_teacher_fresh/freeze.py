"""Reconstruct old models, verify the public archives and use the eight-account practice seed."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys

import numpy as np
import pydantic

from . import replay as r

d,f,check = r.d,r.l.f,r.check
HERE = d.HERE
FILES = ("PLAN.md","sources.json","generator.py","bound.py","replay.py","freeze.py","live.py","test_frozen.py",
         "../../recheck/exposure.json","../student_teacher_residual/lock.json",
         "../student_teacher_residual/live.py","../student_teacher_residual/tree.py",
         "../student_teacher_residual/freeze.py","../student_teacher_objective/lock.json",
         "../student_fresh/live.py","../student_fresh/generator.py","../student_multiorder/scenario.py",
         "../student_slots/study.py","../student_slots/device.py","../student_slots/panel.py")


def stamp():
    names = FILES+tuple("../"+name+"/seed.txt" for name in d.OLD)
    return dict(files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names},
                n=d.N,kinds=list(d.KINDS),arms=list(r.ARMS),primary=list(r.PRIMARY),main=r.MAIN,
                runtime=dict(python=platform.python_version(),numpy=np.__version__,pydantic=pydantic.__version__))


def build(repo,archives):
    assumptions = stamp()
    lock,tables,material,models = f.build(repo)
    check(lock==json.loads((f.HERE/"lock.json").read_bytes()))
    fit = material[0],type(material[1]),tables,models
    sample = r.replay(repo,archives,fit,d.DEV,8)
    check(stamp()==assumptions)
    return dict(assumptions,proof=r.bound.proof(),development=dict(
        inventory=sample["inventory"],calls=sample["tool_calls"],digest=r.g.root(sample))),fit


def paths(argv):
    return Path(argv[1]),Path(argv[2] if len(argv)>2 else argv[1])


if __name__=="__main__":
    print(json.dumps(build(*paths(sys.argv))[0],sort_keys=True,indent=2,allow_nan=False))
