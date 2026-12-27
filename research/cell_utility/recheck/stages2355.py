"""Check the exact partial body and its later replacement without executing either."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys
from .verify import require

ROOT = "research/ndu_completion_20261219/english384_reference_training_20261222/nonzero_recursive_saved_fit_v1"
BEFORE = "8b11fd54ce95238232deb9de501e894e8a0f4602"
AFTER = "0e6de783e344eddabed9618ce18b8b20dcd257b7"


def compare(repo):
    def raw(ref):
        return sp.check_output(["git","--no-lazy-fetch","-C",repo,"show",ref+":"+ROOT+"/NUMERIC_BINDING.json"])
    a,b = raw(BEFORE),raw(AFTER)
    require(len(a)==47531 and len(b)==47926 and b.startswith(a),"not the expected replacement")
    try:
        json.loads(a)
    except json.JSONDecodeError as exc:
        require(exc.pos==len(a),"not an incomplete object")
    else:
        raise ValueError("expected truncation")
    require(isinstance(json.loads(b),dict),"wrong later type")
    return dict(before=BEFORE,after=AFTER,bytes=[len(a),len(b)],prefix=True,
                digests=[sha256(x).hexdigest() for x in (a,b)],complete_delivery_verified=False,
                executed=False,authority=False)


if __name__=="__main__":
    print(json.dumps(compare(Path(sys.argv[1])),sort_keys=True,indent=2))
