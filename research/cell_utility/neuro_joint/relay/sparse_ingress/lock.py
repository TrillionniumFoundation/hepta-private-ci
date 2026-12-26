"""Bind prior split and live transport runs and every new module before timing."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..model import check
from ..split_residual.lock import HERE as PREVIOUS,bind as split
from ..transport.lock import HERE as TRANSPORT,bind as transport


HERE = Path(__file__).parent


def bind(relay,folder):
    previous,saved = split(relay,folder)
    live,_ = transport(relay,folder)
    check(previous==json.loads((PREVIOUS/"frozen.json").read_text()),"split lock")
    check(live==json.loads((TRANSPORT/"frozen.json").read_text()),"transport lock")
    paths = ("PLAN.md","lock.py","actors.py","client.py","codec.py","scoring.py")
    program = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in paths}
    return dict(previous=previous,transport=live["program"],program=program,
                prior=sha256((PREVIOUS/"results.json").read_bytes()).hexdigest(),
                measured=sha256((TRANSPORT/"results.json").read_bytes()).hexdigest()),saved


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
