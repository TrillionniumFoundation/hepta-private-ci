"""Independent CPU arithmetic and pinned HIA gate for all frozen magnitudes."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from curvature_check import Gate,check
from curvature_offer import N,evaluate,LEVELS

HERE = Path(__file__).resolve().parent
SOURCE = "e5b4ce8859b8e4286fe8a45df971c202110aba61c439bc6d084a761a0ae78ee3"


def audit(folder):
    check(sha256((HERE/"curvature_offer.py").read_bytes()).hexdigest()==SOURCE)
    gate = Gate(folder)
    def verify(g,k,m,allow):
        for a,b,h,bit in zip(g.ravel(),k.ravel(),m.ravel(),allow.ravel(),strict=True):
            check(gate.run("ndu_allow",int(a),int(b),int(h))==int(bit))
    try:
        rows = [evaluate(kind,seed,N,False,verify) for kind,seed in (("generic",795301),("flat",795302))]
        check(gate.calls=={"ndu_allow":2*LEVELS*N})
        return dict(data=rows,calls=dict(gate.calls),source=SOURCE)
    finally:
        gate.close()


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
