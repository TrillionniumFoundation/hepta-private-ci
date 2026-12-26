from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from ..direct_blocks.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,reference,models,_ = prior(*args)
    frozen = json.loads((PREVIOUS/"frozen.json").read_text())
    check(source==frozen["source"]==json.loads((PREVIOUS/"source.json").read_text()),"source")
    files = ("PLAN.md","codec.py","lock.py","measure.py","run.py","test_codec.py",
             "../direct_blocks/frozen.json","../direct_blocks/lock.py","../sparse_ingress/codec.py")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}
    return dict(code=code,zlib=zlib.ZLIB_RUNTIME_VERSION),training,reference,models,frozen


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
