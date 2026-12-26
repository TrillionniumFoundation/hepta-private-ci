from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_personal.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,frozen = prior(*args)
    baseline = json.loads((PREVIOUS/"results.json").read_text())
    check(source==baseline["source"]==json.loads((PREVIOUS/"source.json").read_text()),"prior")
    files = ("PLAN.md","lock.py","wire.py","system.py","run.py","test_history.py",
             "../direct_personal/lock.py","../direct_personal/source.json","../direct_personal/results.json",
             "../direct_rows/codec.py","../direct_shards/wire.py","../transport/frames.py")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}),training,frozen,baseline


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
