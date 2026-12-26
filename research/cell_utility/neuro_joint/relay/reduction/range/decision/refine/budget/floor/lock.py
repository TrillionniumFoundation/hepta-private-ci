"""Bind prior hard-budget trials and fixed programs before the two-wave experiment."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from .......model import check
from ..lock import freeze


HERE = Path(__file__).parent


def bind(relay,folder):
    previous,saved = freeze(relay,folder)
    check(previous==json.loads((HERE.parent/"frozen.json").read_text()),"prior lock")
    paths = ("PLAN.md","lock.py","protocol.py","scoring.py","../results.json")
    return dict(previous=previous,program={n:sha256((HERE/n).read_bytes()).hexdigest()
                                          for n in paths}),saved


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
