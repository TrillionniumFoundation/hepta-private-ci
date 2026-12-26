"""Independent exact arithmetic at each owner. Only binary64 responses cross the link."""
from math import inf,nextafter,sqrt,ulp

import numpy as np

from ..direct_shards.wire import N
from ..model import check
from .wire import RESULT,VERIFY


D = 1<<149
M = D**3


def lift(value,scale):
    a,b = float(value).as_integer_ratio()
    check(scale%b==0,"lattice")
    return a*(scale//b)


def prepare(a,y):
    check(np.array_equal(a,a.astype(np.float32)) and np.isin(y,(0.,1.)).all(),"binary32")
    return [(tuple((int(i),lift(row[i],D)) for i in np.flatnonzero(row)),int(label)*D*D)
            for row,label in zip(a,y,strict=True)]


def exact(rows,x):
    beta = [lift(w,D) for w in x]
    result = [0]*N
    for row,target in rows:
        residual = sum(v*beta[i] for i,v in row)-target
        for i,v in row:
            result[i] += v*residual
    return result


def envelope(f):
    center = lift(f,M)
    if not center:
        return 0,0
    n,d = ulp(float(f)).as_integer_ratio()
    return center,(n*M+d-1)//d


def raised(n,d):
    return nextafter(n/d,inf) if n else 0.


def certify(rows,model,link):
    check(model.shape==(N,) and model.dtype==np.dtype("<f4") and np.isfinite(model).all(),"model")
    centers = [4*lift(w,D)*D*D for w in model]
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
    gap = raised(upper,4*M*M)
    radius = nextafter(sqrt(raised(upper,16*M*M)),inf) if upper else 0.
    return dict(residual=sqrt(actual/(M*M)),objective=gap,coefficients=radius)
