from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_roots.lock import bind as prior
from .checks import build


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    source,training,center,_,models,old = prior(relay,reduction,compact,teacher,stack,direct,pcg,line)
    names = ("PLAN.md","build.py","checks.py","sparse.hia","sparse.c","operations.py",
             "bench.py","run.py","lock.py","test_native.py","../direct_roots/lock.py",
             "../../../hia_online/rn64/ldl/check.py")
    signatures = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    calls,identity,times = build(folder)
    return dict(code=signatures,installed=identity,old=source["anchor"]),training,center,models,old,calls,times


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
