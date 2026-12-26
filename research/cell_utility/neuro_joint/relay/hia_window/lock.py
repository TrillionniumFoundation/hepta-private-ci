from hashlib import sha256
import json
import sys

from ..model import check
from ..window_gate.lock import HERE as PRIOR,bind
from .kernel import Batch,HERE


def freeze(hepta,relay,reduction,compact,teacher,mix):
    lock,scalar,saved,constants,prior,data,states = bind(hepta,relay,reduction,compact,teacher,mix)
    check(lock==json.loads((PRIOR/"frozen.json").read_text()),"input lock")
    batch = Batch(scalar.native)
    names = ("PLAN.md","lock.py","batch.hia","kernel.py","session.py","scoring.py","test_batch.py",
             "../window_gate/results.json","../window_gate/frozen.json","../../../hia_online/diagonal.hepta")
    hashes = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    current = dict(code=hashes,identity=batch.identity,experts=lock["experts"])
    return current,scalar,batch,saved,constants,prior,data,states


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1,allow_nan=False))
