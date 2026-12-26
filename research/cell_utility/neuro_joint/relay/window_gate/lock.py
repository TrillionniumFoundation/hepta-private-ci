from hashlib import sha256
import json
from pathlib import Path
import sys

from ..delayed_mix.lock import HERE as PRIOR,freeze
from ..model import check
from .kernel import HERE,Kernel


def bind(hepta,relay,reduction,compact,teacher,mix):
    old,saved,constants,prior,data,states = freeze(relay,reduction,compact,teacher,mix)
    check(old==json.loads((PRIOR/"frozen.json").read_text()),"prior")
    kernel = Kernel(hepta)
    names = ("PLAN.md","gate.hepta","kernel.py","session.py","scoring.py","lock.py",
             "test_window.py","../delayed_mix/results.json","../delayed_mix/frozen.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    lock = dict(kernel=kernel.identity,code=code,experts=old["stamp"])
    return lock,kernel,saved,constants,prior,data,states


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1,allow_nan=False))
