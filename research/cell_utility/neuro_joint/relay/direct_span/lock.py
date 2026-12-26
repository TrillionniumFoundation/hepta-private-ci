from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..direct_line.lock import HERE as PREVIOUS,bind as prior
from ..fit import stamp
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher,stack,direct,pcg,line):
    source,training,models,costs = prior(relay,reduction,compact,teacher,stack,direct,pcg)
    frozen = json.loads((PREVIOUS/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((PREVIOUS/"source.json").read_text()),"source")
    with np.load(Path(line)/"line.npz",allow_pickle=False) as f:
        proposed = {k:f[k] for k in f.files}
    check(stamp(proposed)==frozen["stamp"],"previous models")
    files = ("PLAN.md","basis.py","wire.py","solver.py","lock.py","fit.py","scoring.py",
             "test_span.py","../direct_line/lock.py","../direct_line/results.json",
             "../direct_line/frozen.json","../direct_blocks/results.json",
             "../direct_blocks/frozen.json","../direct_pcg/results.json",
             "../direct_pcg/frozen.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}
    return dict(code=code,anchor=frozen["stamp"]),training,models,costs,proposed


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
