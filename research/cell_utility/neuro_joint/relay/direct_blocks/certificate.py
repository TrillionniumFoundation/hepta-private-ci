"""Same dyadic audit at each of the three positive integer regularization settings."""
from math import inf,nextafter,sqrt

import numpy as np

from ..direct_pcg.certificate import D,M,envelope,exact,lift,raised
from ..direct_pcg.wire import RESULT,VERIFY
from ..direct_shards.wire import N
from ..model import check
from .wire import PATH


def certify(rows,model,link,penalty):
    check(penalty in PATH and isinstance(penalty,int),"positive penalty")
    check(model.shape==(N,) and model.dtype==np.dtype("<f4") and np.isfinite(model).all(),"model")
    centers = [penalty*lift(w,D)*D*D for w in model]
    audit = centers.copy()
    radii = [0]*N
    for i,local in enumerate(rows):
        if i:
            payload = link.send("verify_down",VERIFY,i,1,model.tobytes())
            candidate = np.frombuffer(payload,"<f4")
        else:
            candidate = model
        exact_g = exact(local,candidate)
        audit = [x+y for x,y in zip(audit,exact_g,strict=True)]
        if i:
            binary = np.array([v/M for v in exact_g],"<f8").tobytes()
            raw = link.send("verify_up",RESULT,i,1,binary)
            for j,f in enumerate(np.frombuffer(raw,"<f8")):
                c,r = envelope(f)
                check(abs(c-exact_g[j])<=r,"outside enclosure")
                centers[j] += c
                radii[j] += r
        else:
            centers = [x+y for x,y in zip(centers,exact_g,strict=True)]
    upper = sum((abs(c)+r)**2 for c,r in zip(centers,radii,strict=True))
    actual = sum(v*v for v in audit)
    check(actual<=upper,"residual bound")
    gap = raised(upper,penalty*M*M)
    radius = nextafter(sqrt(raised(upper,penalty**2*M*M)),inf) if upper else 0.
    return dict(residual=sqrt(actual/(M*M)),objective=gap,coefficients=radius)
