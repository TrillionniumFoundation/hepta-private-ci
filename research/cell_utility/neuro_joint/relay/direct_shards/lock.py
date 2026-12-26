from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..fit import stamp
from ..model import check
from ..teacher_stack.lock import HERE as PREVIOUS,freeze


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher,stack):
    source,_,_,prior,_ = freeze(relay,reduction,compact,teacher)
    trained = json.loads((PREVIOUS/"frozen.json").read_text())
    check(trained["source"]==source==json.loads((PREVIOUS/"source.json").read_text()),"program")
    with np.load(Path(stack)/"stack.npz",allow_pickle=False) as f:
        data = {k:f[k] for k in f.files}
    check(stamp(data)==trained["stamp"],"coefficients")
    names = ("PLAN.md","wire.py","fit.py","scoring.py","lock.py","test_shards.py",
             "../teacher_stack/frozen.json","../teacher_stack/results.json",
             "../transport/frames.py","../sparse_ingress/codec.py","../reduction/range/codecs.py")
    signatures = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(program=signatures,previous=trained["stamp"]),data,prior


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
