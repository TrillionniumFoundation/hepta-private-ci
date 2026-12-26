"""Bind five-byte reference, three models, precommitment and new source."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..model import check
from ..reduction.range.decision.refine.budget.floor.lock import HERE as FLOOR,bind


HERE = Path(__file__).parent


def freeze(relay,folder):
    previous,saved = bind(relay,folder)
    check(previous==json.loads((FLOOR/"frozen.json").read_text()),"prior lock")
    paths = ("PLAN.md","lock.py","codec.py","protocol.py","scoring.py")
    program = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in paths}
    return dict(previous=previous,prior=sha256((FLOOR/"results.json").read_bytes()).hexdigest(),
                program=program),saved


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1))
