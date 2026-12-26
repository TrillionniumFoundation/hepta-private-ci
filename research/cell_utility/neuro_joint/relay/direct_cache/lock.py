from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_bitstar.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,reference,baseline,_ = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"prior process")
    names = ("PLAN.md","PROOF.md","codec.py","wire.py","replay.py","run.py","lock.py","test_cache.py",
             "../direct_bitstar/lock.py","../direct_bitstar/source.json","../direct_bitstar/results.json",
             "../direct_tree/replay.py","../direct_tree/source.json")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(code=code),training,reference,baseline,old["panels"]


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
