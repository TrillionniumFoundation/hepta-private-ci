from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_hybrid.lock import HERE as BASE,bind as prior
from ..direct_schur.lock import HERE as SOURCE
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_ = prior(*args)
    baseline = json.loads((BASE/"results.json").read_text())
    old = json.loads((SOURCE/"results.json").read_text())
    check(source==baseline["source"]==json.loads((BASE/"source.json").read_text()),"prior")
    names = ("PLAN.md","PROOF.md","prefix.py","schedule.py","replay.py","lock.py","run.py","test_rotate.py",
             "../direct_hybrid/lock.py","../direct_hybrid/source.json","../direct_hybrid/results.json",
             "../direct_schur/results.json")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}),training,old,baseline


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
