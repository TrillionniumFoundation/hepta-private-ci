from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_cache.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,reference,baseline,_ = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"prior")
    names = ("PLAN.md","PROOF.md","wire.py","replay.py","lock.py","run.py","test_pin.py",
             "../direct_cache/lock.py","../direct_cache/source.json","../direct_cache/results.json")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(code=code),training,reference,baseline,old["panels"]


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
