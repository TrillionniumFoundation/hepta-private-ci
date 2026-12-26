from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_cache.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,_,star = prior(*args)
    data = json.loads((BASE/"results.json").read_text())
    check(source==data["source"]==json.loads((BASE/"source.json").read_text()),"absolute controls")
    names = ("PLAN.md","PROOF.md","plane.py","wire.py","replay.py","test_plane.py","run.py","lock.py",
             "../direct_cache/lock.py","../direct_cache/source.json","../direct_cache/results.json",
             "../direct_pin/wire.py","../direct_bitstar/protocol.py","../direct_schur/exact.py",
             "../direct_schur/project.py","../direct_shrink/metric.py","../direct_shards/scoring.py")
    return dict(code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}),training,star,data["panels"]


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
