"""Bind source, public simulation pins and the unedited SGD models."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..model import check
from ..native_edit.lock import HERE as NATIVE,bind


HERE = Path(__file__).resolve().parent


def freeze(relay,reduction,compact):
    old,base,saved,constants,_ = bind(relay,reduction,compact)
    check(old==json.loads((NATIVE/"source.json").read_text()),"original fitted inputs")
    paths = ("PLAN.md","lock.py","streams.py","fit.py","scoring.py","test_streams.py",
             "../reduction/fit.py","../reduction/range/codecs.py","../../../prefix.py",
             "../../../inputs.json","../../../transfer_domain/dialogue/events.py",
             "../../../transfer_domain/freeze.py","../../../transfer_domain/visibility.py")
    hashes = {name:sha256((HERE/name).read_bytes()).hexdigest() for name in paths}
    return dict(program=hashes,prior=old),base,saved,constants


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1))
