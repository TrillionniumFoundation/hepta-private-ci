from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_bids.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_ = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"prior")
    names = ("PLAN.md","PROOF.md","protocol.py","replay.py","lock.py","run.py","test_hybrid.py",
             "../direct_bids/lock.py","../direct_bids/source.json","../direct_bids/results.json",
             "../direct_bids/test_bids.py")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}),training,old


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
