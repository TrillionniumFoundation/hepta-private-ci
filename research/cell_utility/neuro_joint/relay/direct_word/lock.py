from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_packed.lock import HERE as SOURCE,bind as prior
from ..model import check
from .checks import build


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    source,training,center,models,old,calls,times = prior(
        relay,reduction,compact,teacher,stack,direct,pcg,line,folder)
    check(source==json.loads((SOURCE/"source.json").read_text()),"prior")
    names = ("PLAN.md","word.py","bench.py","run.py","checks.py","lock.py","test_word.py",
             "../direct_packed/source.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    extra,images,times["v9"] = build(folder,calls["c"],source["prior"]["installed"]["checks"])
    calls.update(extra)
    return dict(code=code,prior=source,v9=images),training,center,models,old,calls,times


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
