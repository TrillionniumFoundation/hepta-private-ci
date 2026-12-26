"""Recompute the already released aggregate policy from approved training only."""
import json
from pathlib import Path
import sys

from ..student_teacher_calibrated import train


def aggregate(repo):
    lock,(models,_,_) = train.build(repo)
    train.check(lock==json.loads((train.HERE/"lock.json").read_bytes()))
    train.check(train.l.summary(models)==lock["policy"])
    return models


if __name__=="__main__":
    print(json.dumps(aggregate(Path(sys.argv[1])),sort_keys=True,indent=2))
