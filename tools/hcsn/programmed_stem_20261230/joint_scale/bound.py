"""Ideal, open-loop source reconstruction. Rational estimates on the query kernel."""
import math,sys,json
from fractions import Fraction as F
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import Layout
import numpy as np

def analyze(key):
    g=Layout(key)
    a,b,c=g.U[0,0],g.U[0,1],g.U[0,-1]
    eye=np.eye(g.N)
    expected=b+(a-b)*eye
    expected[-1,0]=expected[0,-1]=c
    assert np.array_equal(expected,g.U)
    floor=float(a-b-abs(c-b))
    assert floor>0 and np.linalg.eigvalsh(g.U).min()+1e-14>=floor
    eta=F(129,128)*sum(F(math.comb(7,k),1+128**(2*k-1)) for k in range(1,8))
    # exp(28)>10^12 by a positive partial Taylor sum.
    s=sum(F(28**i,math.factorial(i)) for i in range(70))
    assert s>10**12
    t=len(g.tags)
    spill=129*(1+F(1,128**2))**7*((1+F(1,10**12))**t-1)
    assert spill<F(1,10**9) and eta+spill<F(56,1000)
    return dict(size=g.size,eigen_lower_double=floor,query_interference_fraction=str(eta),
                query_interference=float(eta),off_tag_upper=float(spill),
                ideal_min=float(1-eta-spill),ideal_illegal_max=float(spill))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps([analyze(k) for k in ('05','10')],indent=1,sort_keys=True))
