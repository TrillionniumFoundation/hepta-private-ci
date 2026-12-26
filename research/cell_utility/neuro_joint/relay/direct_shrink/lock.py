from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_lexical.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,_ = prior(*args)
    old = json.loads((PREVIOUS/"results.json").read_text())
    check(source==old["source"]==json.loads((PREVIOUS/"source.json").read_text()),"prior")
    names = ("PLAN.md","lock.py","metric.py","schedule.py","run.py","test_shrink.py",
             "../direct_lexical/lock.py","../direct_lexical/source.json","../direct_lexical/results.json")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}),training,old


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
