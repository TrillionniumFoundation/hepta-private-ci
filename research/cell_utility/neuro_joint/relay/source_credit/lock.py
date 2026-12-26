"""Bind all prior native learning and the public input parser before computing coalition models."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..model import check
from ..online_feedback.lock import HERE as ONLINE,bind


HERE = Path(__file__).parent


def freeze(relay,reduction,compact,native):
    old,base,saved,constants,previous = bind(relay,reduction,compact,native)
    check(old==json.loads((ONLINE/"frozen.json").read_text()),"online lock")
    paths = ("PLAN.md","lock.py","fit.py","game.py","panels.py","scoring.py",
             "../online_feedback/results.json","../../../transfer_domain/dialogue/events.py",
             "../../../transfer_domain/freeze.py","../../../transfer_domain/methods/model.py")
    program = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in paths}
    return dict(previous=old,program=program),base,saved,constants,previous


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1))
