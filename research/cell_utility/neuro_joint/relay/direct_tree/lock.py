from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_bitpack.lock import HERE as BASE,bind as prior
from ..direct_schur.lock import HERE as SOURCE
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,_,_ = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    reference = json.loads((SOURCE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"baseline")
    check(reference["source"]==json.loads((SOURCE/"source.json").read_text()),"guard source")
    names = ("PLAN.md","PROOF.md","codec.py","network.py","replay.py","run.py","lock.py","test_tree.py",
             "../direct_bitpack/lock.py","../direct_bitpack/source.json","../direct_bitpack/results.json",
             "../direct_schur/source.json","../direct_schur/results.json","../direct_process/test_process.py")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(code=code),training,reference["panels"],old["panels"]


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
