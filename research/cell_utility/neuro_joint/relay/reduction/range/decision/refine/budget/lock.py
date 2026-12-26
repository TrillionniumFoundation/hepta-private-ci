"""Bind the uncapped protocol and exposed scores before testing the cap."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ......model import check
from ..lock import bind


HERE = Path(__file__).parent


def freeze(relay,folder):
    previous,saved = bind(relay,folder)
    check(previous==json.loads((HERE.parent/"frozen.json").read_text()),"prior lock")
    paths = ("PLAN.md","lock.py","protocol.py","scoring.py","../results.json")
    return dict(previous=previous,program={n:sha256((HERE/n).read_bytes()).hexdigest()
                                          for n in paths}),saved


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1))
