"""Load frozen policies, hash study code, run a small labeled development exercise."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys

import numpy as np
import pydantic
import scipy
from threadpoolctl import threadpool_limits

from prefix import root
from ..student_public import train as prior
from . import generator as data, study

HERE = Path(__file__).parent
MODULES = ("student_memory", "student_selective", "student_dialogue", "student_collision",
           "student_leaf", "student_coupling", "student_public", "amplitude", "tool_choices")
FILES = ("PLAN.md", "generator.py", "study.py", "freeze.py", "live.py", "test_frozen.py",
         "../../student/retail.py", "../../student/features.py", "../../prefix.py",
         "../../inputs.json", "../profile_edit/train.py")


def sources():
    files = list(FILES)
    for name in MODULES:
        parts = sorted(x.name for x in (HERE.parent/name).glob("*.py") if not x.name.startswith("test_"))
        if (HERE.parent/name/"lock.json").exists():
            parts.append("lock.json")
        files.extend(f"../{name}/{entry}" for entry in parts)
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in files}


def assumptions():
    return dict(n=data.N, policies=list(study.KEYS), main=study.MAIN, groups=list(data.GROUPS),
                sources=sources(), runtime=dict(python=platform.python_version(), numpy=np.__version__,
                                                scipy=scipy.__version__, pydantic=pydantic.__version__))


def load(repo):
    before, (lock, plans, (tools, db, _, reader)) = prior.build(repo)
    data.check(before == json.loads((prior.HERE/"lock.json").read_bytes()))
    return lock, plans, tools, type(db), reader


def build(repo):
    stamp = assumptions()
    inputs = load(repo)
    exercise = study.evaluate(repo, data.DEV, 8, *inputs)
    data.check(stamp == assumptions())
    # This development sample is never added to the final denominator.
    return dict(stamp, exposure=exercise["exposure"],
                development=dict(n=exercise["data"]["accounts"], data=exercise["data"]["cases"],
                                 scores=root(exercise["results"]), pristine=exercise["pristine"]))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(build(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
