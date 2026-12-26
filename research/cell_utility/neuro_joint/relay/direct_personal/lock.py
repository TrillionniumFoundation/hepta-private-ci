from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_stream.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,_ = prior(*args)
    frozen = json.loads((PREVIOUS/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((PREVIOUS/"source.json").read_text()),"prior")
    files = ("PLAN.md","lock.py","edit.py","run.py","test_edit.py","../direct_stream/source.json",
             "../direct_stream/frozen.json","../direct_stream/lock.py","../direct_shards/fit.py",
             "../direct_shards/wire.py")
    return dict(code={n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}),training,frozen


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
