"""Refine the two branch slopes in a narrower interval for distributed writes."""
import json
from fractions import Fraction as Q
from pathlib import Path
import sys

from graded import bound as B
from graded.refine import weight_bounds, decimal, TICKS

R=Q("4e-8")
D=Q("9e-7")
N=1024


def proof():
    B.t.certificate()
    B.t.smooth()
    maxima=[]
    for i,c in enumerate(B.CENTER):
        half=R/16
        maximum=Q(0)
        for j in range(16):
            x,r,v,w=B.propagate(c+(2*j+1-16)*half,half,TICKS)
            _,loss=weight_bounds(i,abs(x-B.ANCHOR[i])+r+B.EPS)
            dev=(abs(v-B.SLOPE[i])+w)/abs(B.SLOPE[i])+loss*(abs(v)+w)
            maximum=max(dev,maximum)
        assert maximum<D
        maxima.append(decimal(maximum))
    assert (1+D)**N<Q("1.001")
    assert Q("3.9e-8")*(1+D)**N<R
    return dict(slope_error=maxima,derivative_tolerance=str(D),radius=str(R),
                max_suffix=decimal((1+D)**N),depth=N)


if __name__=="__main__":
    assert __debug__
    v=proof()
    file=Path(__file__).with_suffix('.json')
    if '--write' in sys.argv:
        file.write_text(json.dumps(v,indent=2)+"\n")
    assert json.loads(file.read_text())==v
    print(v)
