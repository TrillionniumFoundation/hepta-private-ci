"""Exact-rational spot checks for the hardware arithmetic profile."""
from collections import Counter
import ctypes
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
from random import Random
from struct import Struct
import sys

from sequence_cell import Cell,need

PAIR,QUAD = Struct("<dd"),Struct("<4d")
TINY = math.ulp(0.)
NORMAL = sys.float_info.min


def signed(x):
    return math.copysign(1.,x)<0


def reference(a,b):
    need(math.isfinite(a) and math.isfinite(b) and b!=0.,"finite input")
    u,v = Q(a),Q(b)
    signs = (signed(a) and signed(b),signed(a) and not signed(b),
             signed(a)!=signed(b),signed(a)!=signed(b))
    vals = (u+v,u-v,u*v,u/v)
    # Zero from cancellation of opposite non-zero quantities is positive
    # in round-to-nearest mode. Exact zeros from signed operands use IEEE signs.
    return tuple(float(z) if z else (-0. if neg else 0.) for z,neg in zip(vals,signs,strict=True))


def probes():
    edges = [TINY,2*TINY,NORMAL-TINY,NORMAL,NORMAL+TINY,2.**-53,2.**-52,
             math.nextafter(.5,0.),.5,math.nextafter(.5,1.),math.nextafter(1.,0.),
             1.,math.nextafter(1.,2.),1.5,2.,3.,5.,2.**53,2.**500]
    rng = Random(291217)
    pairs = [(a,b) for a in (0.,-0.,*edges,*[-x for x in edges])
             for b in (*edges,*[-x for x in edges])]
    def sample():
        x = math.ldexp(1.+rng.getrandbits(52)*2.**-52,rng.randrange(-500,501))
        return -x if rng.getrandbits(1) else x
    pairs.extend((sample(),sample()) for _ in range(4096))
    for a,b in pairs:
        try:
            z = reference(a,b)
        except OverflowError:
            continue
        need(all(math.isfinite(x) for x in z),"finite output")
        yield a,b,z


def run(image,identity):
    runtime = ctypes.CDLL(None)
    need(runtime.fegetround()==0,"round-to-nearest")
    probe = Cell(image,identity)
    count = Counter()
    request,outcome = sha256(),sha256()
    for x,y,ys in probes():
        data = PAIR.pack(x,y)
        status,result = probe.invoke(data,32,256)
        need(status==0 and result==QUAD.pack(*ys),"binary64 "+str((x,y)))
        request.update(data)
        outcome.update(result)
        count["pairs"] += 1
        for v in ys:
            count["results"] += 1
            count["negative_zero"] += int(v==0 and signed(v))
            count["subnormal"] += int(0<abs(v)<NORMAL)
    need(runtime.fegetround()==0 and count["negative_zero"] and count["subnormal"],"environment")
    return dict(counts=dict(count),input=request.hexdigest(),output=outcome.hexdigest(),
                source=sha256(Path(__file__).read_bytes()).hexdigest(),image=identity,
                finite_inputs_and_results_only=True,round_to_nearest=True)


if __name__=="__main__":
    folder = Path(sys.argv[1])
    images = json.loads((folder/"images.json").read_bytes())["programs"]
    r = run(folder/"arithmetic0/kernel.so",images["arithmetic"]["image"])
    with Path(sys.argv[2]).open("x") as f:
        print(json.dumps(r,sort_keys=True),file=f)
    print(r)
