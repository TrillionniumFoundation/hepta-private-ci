from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..direct_shards.lock import HERE as PRIOR,bind
from ..fit import stamp
from ..model import check


HERE = Path(__file__).resolve().parent


def freeze(relay,reduction,compact,teacher,stack,direct):
    source,_,prior = bind(relay,reduction,compact,teacher,stack)
    fitted = json.loads((PRIOR/"frozen.json").read_text())
    check(source==fitted["source"]==json.loads((PRIOR/"source.json").read_text()),"source")
    with np.load(Path(direct)/"direct.npz",allow_pickle=False) as f:
        models = {k:f[k] for k in f.files}
    check(stamp(models)==fitted["stamp"],"models")
    files = ("PLAN.md","AUDIT.md","protocol.py","client.py","lock.py","scoring.py","test_live.py",
             "../transport/client.py","../direct_shards/frozen.json","../direct_shards/results.json")
    signatures = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}
    return dict(program=signatures,previous=fitted["stamp"]),prior,fitted,models


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1))
