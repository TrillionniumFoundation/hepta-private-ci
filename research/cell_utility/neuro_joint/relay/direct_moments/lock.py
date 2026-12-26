from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_rotate.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,baseline = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"prior")
    names = ("PLAN.md","PROOF.md","codec.py","replay.py","lock.py","run.py","test_codec.py",
             "../direct_rotate/lock.py","../direct_rotate/source.json","../direct_rotate/results.json",
             "../direct_bids/replay.py","../direct_history/wire.py","../direct_lexical/wire.py",
             "../direct_shards/wire.py","../transport/client.py","../transport/frames.py",
             "../../../transfer_domain/freeze.py")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}),training,old,baseline


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
