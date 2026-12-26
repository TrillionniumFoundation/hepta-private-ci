from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_socket.lock import HERE as SOURCE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_,_,records,clocks = prior(*args)
    check(source==json.loads((SOURCE/"source.json").read_text()),"prior")
    names = ("PLAN.md","protocol.py","worker.py","reference.py","client.py","lock.py","run.py",
             "test_stream.py","../direct_socket/source.json","../direct_socket/lock.py",
             "../direct_socket/results.json","../direct_rows/measure.py","../direct_rows/codec.py",
             "../direct_shards/scoring.py","../sparse_ingress/codec.py","../teacher_transfer/scoring.py")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(code=code,images=source["images"]),training,records,clocks


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
