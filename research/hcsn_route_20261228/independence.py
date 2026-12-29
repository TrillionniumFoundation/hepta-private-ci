"""Estimate off-subspace coupling using stored F32 rows, independent of any example set."""
import argparse
import json
from pathlib import Path
import numpy as np
if __package__:
    from .fusion import Shared,SIZES,ROWS,PROTECTED,require
else:
    from fusion import Shared,SIZES,ROWS,PROTECTED,require


def bound(shared):
    # Same role input, arbitrary change of all partners. Each partner vector has norm sqrt(d)/2.
    # Thus row i can move by <= sqrt(d) * sum_{j != own(i)} ||w_i U_j||_2.
    # Numerical estimates use F64 accumulation and exclude carrier quantization/RMS arithmetic.
    d = shared.d
    live = np.flatnonzero(~np.isin(np.arange(d),PROTECTED))
    result = {}
    for name,w in zip(['drive','time'],shared.weights):
        values = []
        for group,ix in enumerate([*ROWS,live]):
            rows = w[ix].astype(float)
            leakage = np.zeros(len(ix))
            for other,u in enumerate(shared.matrices):
                if other!=group:
                    leakage += np.linalg.norm(rows@u,axis=1)
            upper = float(np.sqrt(d)*leakage.max())
            require(np.isfinite(upper),'finite estimate')
            values.append(upper)
        result[name] = values
    return dict(size=shared.size,digest=shared.identity,changing_all_partners=result)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['models','drives','patch']:
        p.add_argument(name,type=Path)
    args = p.parse_args()
    for key in SIZES:
        output = bound(Shared(key,args.models,args.drives,args.patch))
        print(json.dumps(output,sort_keys=True,allow_nan=False))
