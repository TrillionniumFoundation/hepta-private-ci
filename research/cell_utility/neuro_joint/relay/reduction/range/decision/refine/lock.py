"""Bind three prior programs, the current source and the original model snapshots."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from .....model import check
from ..lock import freeze


HERE = Path(__file__).parent


def bind(relay,folder):
    old,saved = freeze(relay,folder)
    check(old==json.loads((HERE.parent/"frozen.json").read_text()),"prior lock")
    paths = ("PLAN.md","codec.py","lock.py","scoring.py","../results.json")
    sig = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in paths}
    return dict(previous=old,program=sig),saved


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
