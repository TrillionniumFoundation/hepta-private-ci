"""Bind the online trials to the independently computed native reference."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..fit import stamp
from ..model import check
from ..native_edit.lock import HERE as NATIVE,bind as native_lock
from ..sparse_ingress.lock import HERE as SPARSE,bind as sparse_lock


HERE = Path(__file__).parent


def bind(relay,reduction,compact,native):
    src,base,saved,constants,_ = native_lock(relay,reduction,compact)
    previous = json.loads((NATIVE/"frozen.json").read_text())
    check(src==previous["source"]==json.loads((NATIVE/"source.json").read_text()),"reference")
    other,_ = sparse_lock(relay,reduction)
    check(other==json.loads((SPARSE/"frozen.json").read_text()),"transport")
    with np.load(Path(native)/"updates.npz",allow_pickle=False) as f:
        archive = {k:f[k] for k in f.files}
    check(stamp(archive)==previous["stamp"],"fit")
    paths = ("PLAN.md","lock.py","transport.py","session.py","scoring.py",
             "../native_edit/frozen.json","../sparse_ingress/frozen.json")
    program = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in paths}
    return dict(program=program,source=src,prior=previous["stamp"]),base,saved,constants,archive


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
