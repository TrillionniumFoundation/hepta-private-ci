"""Control trajectories, the sharp switch boundary and the seven prior real files."""
from itertools import product
import json
from pathlib import Path
import sys

from sense_prepare import HERE,check,digest

ASSET = "d05b7456a0e6446edff5f9e815bb5e3f01555352f75d78e0029cc2151d66a7c7"


def batch():
    yield "steps",[[960,1,-1088,0,32],[0,1,-3,428,-64],[1,1,-1088,-20,-50],[1,-960,960,-1088,960,1,0,-1088]]
    for name,up,down in [("equal",64,64),("large_loss",1,1088),("large_gain",960,1)]:
        yield name,[list(z) for z in product((-down,up),repeat=5)]
    yield "boundary",[[1,s-1,c,d,64] for s in (2,3,10,101,435,436)
                      for c in sorted({max(-1088,(-5*s)//2+j) for j in (-1,0,1)})
                      for d in (-64,0,64)]
    bundle = HERE/"cause_inputs_known.json"
    check(digest(bundle)==ASSET,"known tasks")
    rows = [c["gains"] for c in json.loads(bundle.read_bytes())["cases"]]
    yield "known",[g[:3+k]+g[-2:] for k in range(4) for g in rows]


if __name__=="__main__":
    root = Path(sys.argv[1])
    root.mkdir(mode=0o700)
    for key,values in batch():
        p = root/(key+".json")
        check(len(set(map(tuple,values)))==len(values) or key=="known","distinct")
        with p.open("x") as f:
            json.dump(values,f)
        print(key,len(values),digest(p))
