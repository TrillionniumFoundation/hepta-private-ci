from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_shrink.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_ = prior(*args)
    old = json.loads((PREVIOUS/"results.json").read_text())
    check(source==old["source"]==json.loads((PREVIOUS/"source.json").read_text()),"prior")
    names = ("PLAN.md","exact.py","project.py","exchange.py","lock.py","run.py","test_schur.py",
             "../direct_shrink/lock.py","../direct_shrink/source.json","../direct_shrink/results.json",
             "../direct_line/dyadic.py")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}),training,old


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
