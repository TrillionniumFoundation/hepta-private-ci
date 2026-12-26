from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_projection.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,old,_ = prior(*args)
    check(source==json.loads((BASE/"source.json").read_text()),"prior")
    names = ("PLAN.md","protocol.py","reference.py","worker.py","client.py","lock.py","run.py",
             "test_process.py","../direct_projection/lock.py","../direct_projection/source.json",
             "../direct_socket/client.py","../direct_socket/wire.py","../direct_stream/protocol.py",
             "../direct_live/client.py","../transport/frames.py","../transport/client.py",
             "../sparse_ingress/codec.py","../reduction/range/codecs.py","../direct_stream/test_stream.py")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    images = source["images"]
    records = [(k,str(args[-1]/(k+"_1.so")),v) for k,v in images.items()]
    return dict(code=code,images=images),training,old,records


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
