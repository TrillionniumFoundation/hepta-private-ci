from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_plane.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,_ = prior(*args)
    data = json.loads((BASE/"results.json").read_text())
    check(source==data["source"]==json.loads((BASE/"source.json").read_text()),"original plane")
    names = ("PLAN.md","PROOF.md","codec.py","wire.py","replay.py","test_residual.py","run.py","lock.py",
             "../direct_plane/lock.py","../direct_plane/source.json","../direct_plane/results.json",
             "../direct_plane/wire.py","../direct_plane/plane.py","../direct_plane/replay.py")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}),training,data["panels"]


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
