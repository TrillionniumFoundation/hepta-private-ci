from hashlib import sha256
import json
from pathlib import Path
import sys

from ..task_mix.lock import bind


HERE = Path(__file__).resolve().parent


def freeze(relay,reduction,compact,teacher):
    _,saved,constants,prior,data = bind(relay,reduction,compact,teacher)
    paths = ("PLAN.md","select.py","fit.py","scoring.py","lock.py","test_selection.py",
             "../teacher_transfer/results.json","../teacher_transfer/frozen.json","../task_mix/lock.py")
    code = {name:sha256((HERE/name).read_bytes()).hexdigest() for name in paths}
    return dict(program=code,prior=prior["stamp"]),saved,constants,prior,data


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1))
