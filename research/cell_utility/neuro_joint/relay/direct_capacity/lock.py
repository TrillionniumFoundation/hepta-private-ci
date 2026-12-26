from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_tree.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,reference,baseline = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"prior tree")
    names = ("PLAN.md","PROOF.md","policy.py","replay.py","run.py","lock.py","test_policy.py",
             "../direct_tree/lock.py","../direct_tree/source.json","../direct_tree/results.json")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(code=code),training,reference,baseline,old["panels"]


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
