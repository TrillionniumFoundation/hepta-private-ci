from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_schur.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,old = prior(*args)
    diagonal = json.loads((PREVIOUS/"results.json").read_text())
    check(source==diagonal["source"]==json.loads((PREVIOUS/"source.json").read_text()),"prior")
    check(diagonal["method"]=="diagonal","fixed base")
    names = ("PLAN.md","lock.py","run.py","test_half.py","../direct_schur/lock.py",
             "../direct_schur/source.json","../direct_schur/results.json",
             "../direct_schur/report.py","../direct_schur/test_results.py")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}),training,old


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
