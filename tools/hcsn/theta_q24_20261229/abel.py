"""All time spectral bound using exact rational arithmetic on binary64 inputs."""
from fractions import Fraction
import json
import math
import sys
from pathlib import Path

import numpy as np
from .lock import inputs,PUB
from .kernels import Q,F,N,need


def ceiling(x):
    y=float(x)
    return y if Fraction(y)>=x else math.nextafter(y,math.inf)


def certificate(m,u,w):
    need(len(w)==N and min(w)>=0 and sum(map(int,w))==Q,"simplex")
    need(len(u)==N and np.all(np.diff(m.rates)>0) and m.rates[0]>0,"ordered rates")
    diff=[Fraction(int(a),Q)-Fraction(float(b)) for a,b in zip(w,u)]
    cum=[sum(diff[:i+1]) for i in range(N)]
    j=max(range(N),key=lambda k:abs(cum[k]))
    exact=abs(cum[j])+Fraction(1,2*F)
    return dict(peak_index=j,max_partial_in_units=ceiling(abs(cum[j])*Q),
        bound=ceiling(exact),exact=str(exact),l1_bound=ceiling(sum(map(abs,diff))+Fraction(1,2*F)),
        bits_nonzero=sum(int(x)>0 for x in w),feature_lattice=F,weight_lattice=Q)


if __name__=="__main__":
    m,u=inputs(Path(sys.argv[1]))
    print(json.dumps(certificate(m,u,json.loads((PUB/"LOCK.json").read_bytes())["weights"]),indent=2))
