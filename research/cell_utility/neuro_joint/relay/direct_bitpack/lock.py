from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_moments.lock import HERE as BASE,bind as prior
from ..model import check
from .checks import build


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,_ = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"prior")
    names = ("PLAN.md","PROOF.md","codec.py","build.py","counts.hia.in","counts.c","checks.py",
             "replay.py","lock.py","run.py","test_kernel.py","../direct_moments/lock.py",
             "../direct_moments/source.json","../direct_moments/results.json")
    kernels,images,timing = build(args[-1])
    return (dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names},images=images),
            training,old,kernels,timing)


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
