from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_schur.lock import HERE as BASE,bind as prior
from ..direct_socket.worker import load
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,_ = prior(*args)
    old = json.loads((BASE/"results.json").read_text())
    check(source==old["source"]==json.loads((BASE/"source.json").read_text()),"prior")
    names = ("PLAN.md","lock.py","run.py","rectangles.py","test_projection.py",
             "../direct_schur/lock.py","../direct_schur/source.json","../direct_schur/results.json",
             "../direct_packed/adapter.py","../direct_native/operations.py",
             "../direct_socket/worker.py","../direct_socket/source.json")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    images = json.loads((HERE/"../direct_socket/source.json").read_text())["images"]
    records = [(k,str(args[-1]/(k+"_1.so")),v) for k,v in images.items()]
    return dict(code=code,images=images),training,old,load(records)


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
