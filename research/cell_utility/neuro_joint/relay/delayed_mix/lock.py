from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..fit import stamp
from ..model import check
from ..task_mix.lock import HERE as MIX,bind


HERE = Path(__file__).resolve().parent


def freeze(relay,reduction,compact,teacher,mix):
    source,saved,constants,prior,data = bind(relay,reduction,compact,teacher)
    old = json.loads((MIX/"frozen.json").read_text())
    check(old["source"]==source==json.loads((MIX/"source.json").read_text()),"prior inputs")
    with np.load(Path(mix)/"experts.npz",allow_pickle=False) as f:
        states = {k:f[k] for k in f.files}
    check(old["stamp"]==stamp(states),"expert state")
    files = ("PLAN.md","ledger.py","replay.py","lock.py","scoring.py","test_receipts.py",
             "../task_mix/frozen.json","../task_mix/results.json")
    program = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}
    return dict(program=program,stamp=old["stamp"]),saved,constants,prior,data,states


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1))
