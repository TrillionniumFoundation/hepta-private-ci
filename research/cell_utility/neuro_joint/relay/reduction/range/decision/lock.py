"""Bind the upstream deployment and decision rule. No new training."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ....model import check
from ..lock import inputs


HERE = Path(__file__).parent


def freeze(relay,folder):
    previous,saved,_ = inputs(relay,folder)
    check(previous==json.loads((HERE.parent/"frozen.json").read_text()),"parent lock")
    files = ("PLAN.md","verifier.py","lock.py","scoring.py","../results.json")
    checks = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in files}
    return dict(previous=previous,program=checks),saved


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1))
