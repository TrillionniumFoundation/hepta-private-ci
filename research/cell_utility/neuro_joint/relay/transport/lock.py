"""Bind aged replay and dependencies before transport measurements."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..gradient_bounds.lock import HERE as PREVIOUS,freeze
from ..model import check


HERE = Path(__file__).parent


def bind(relay,folder):
    previous,saved = freeze(relay,folder)
    check(previous==json.loads((PREVIOUS/"frozen.json").read_text()),"prior lock")
    paths = ("PLAN.md","lock.py","actors.py","client.py","frames.py","scoring.py")
    program = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in paths}
    return dict(previous=previous,prior=sha256((PREVIOUS/"results.json").read_bytes()).hexdigest(),
                program=program),saved


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
