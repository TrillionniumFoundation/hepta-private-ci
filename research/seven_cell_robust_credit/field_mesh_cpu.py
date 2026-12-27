"""Independent full mesh check using the pinned CPU compiler in bounded slices."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

from field_compact import Compact, PARAMS, Q, SIZES, require


def grid(name, compiler):
    n,m = SIZES[name]
    compact = Compact(name,None)
    def at(table):
        return np.asarray(table,dtype=np.float64)/Q
    inv,post,gate = map(at,(compact.inverse,compact.belief,compact.gate))
    slots = 0
    checksums, maxima = [], []
    for role,spec in enumerate(compiler.tensor_specs(name)[:7]):
        require(spec.shape == (n,n,n,m,14) and role == spec.owner)
        message = at(compact.message[role])
        decay = at(compact.discount[role])
        gain,tonic,cost,_,shift = PARAMS[role]
        digest, maximum = sha256(),np.zeros(14)
        for first in range(0, n**3*m, 16384):
            count = min(16384, n**3*m-first)
            raw = compiler.fill_weights(spec,first*14,count*14)
            require(raw.dtype == np.float32 and len(raw) == 14*count)
            digest.update(raw.astype("<f4",copy=False).tobytes())
            slots += len(raw)
            q,l = divmod(np.arange(first,first+count),m)
            q,k = divmod(q,n)
            i,j = divmod(q,n)
            x,y = 2*i/(n-1)-1,2*j/(n-1)-1
            u,b = k/(n-1),(l/(m-1))**2
            p = post[2*i+j]
            e = y-x
            v = -(.5+cost)*e*e-.1*u-.05*(1-b)
            approx = np.column_stack((
                gain*e*inv[k]+tonic*x, 1.5*(u-.5)+.5*(1-b)-.25*y+shift,
                p, e, x+.25*(1-u)*e, v, u, gate[l]*(1-.5*u),
                decay[k]*(1-.25*e*e), (1-u)*b,.5*u*b, v+b*p-.15*u,
                b*message[i+j],u+.5*(1-b)))
            maximum = np.maximum(maximum,np.max(np.abs(raw.reshape(count,14)-approx),axis=0))
        require(np.isfinite(maximum).all() and maximum.max() < 5e-7)
        checksums.append(digest.hexdigest())
        maxima.append(maximum.tolist())
    require(slots == math.prod((7,n,n,n,m,14)))
    return dict(n=n,m=m,table=compact.count,slots=slots,errors=maxima,
                maximum=max(map(max,maxima)),sha256=checksums)


def main(root):
    here = Path(__file__).resolve().parent
    pin = json.loads((here/"field_pin.json").read_bytes())
    for name, digest in pin["inputs"].items():
        require(sha256((root/name).read_bytes()).hexdigest() == digest)
    sys.path.insert(0,str(root.resolve()))
    from tools.hcsn.foundation_20261227 import program
    return [grid(name,program) for name in ("0.1B","0.5B","1B")]


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,allow_nan=False))
