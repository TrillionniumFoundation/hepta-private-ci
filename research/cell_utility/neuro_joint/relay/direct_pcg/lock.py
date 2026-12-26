from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_live.lock import freeze


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher,stack,direct):
    _,prior,fitted,models = freeze(relay,reduction,compact,teacher,stack,direct)
    names = ("PLAN.md","certificate.py","wire.py","solver.py","lock.py","fit.py","scoring.py",
             "test_pcg.py","../direct_live/lock.py","../direct_shards/frozen.json","../direct_shards/results.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    return dict(code=code,reference=fitted["stamp"]),prior,fitted,models


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
