from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_schur.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_ = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"prior")
    names = ("PLAN.md","PROOF.md","bids.py","replay.py","lock.py","run.py","test_bids.py",
             "../direct_schur/lock.py","../direct_schur/source.json","../direct_schur/results.json",
             "../direct_rows/codec.py","../direct_rows/measure.py","../direct_stream/test_stream.py")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(code=code),training,old


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
