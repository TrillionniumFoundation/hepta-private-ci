"""Two local s samples and previous nominal drive suffice for a slow-state estimate."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
import json
import sys
import numpy as np
from implicit.cell import channels,step,R0
from implicit.certify import bern
from implicit import tube as T, finite as F
from .certify import quiet_metric,energy


ERR_S=Q('1e-6')
ERR_U=Q('2e-6')
ERR_SLOT=Q('9e-7')
MAX=Q('1e-5')
B=T.B
DT=2*T.A


def estimate(previous_s,current_s,previous_command):
    mid=(previous_s+current_s)*.5
    c,r,_,_=channels(mid)
    return r+(1-float(B))*((current_s-previous_s)/float(DT)+c-previous_command)


def interval(previous_s,current_s,previous_command):
    # Floating implementation of real endpoint formulas, not outward rounded.
    e,d,t=map(float,(ERR_S,ERR_U,F.LOCAL))
    lo=estimate(previous_s+e,current_s-e-t,previous_command+d)-t
    hi=estimate(previous_s-e,current_s+e+t,previous_command-d)+t
    return lo,hi


def proof():
    assert F.LOCAL<=Q('1e-11')
    for _,_,c,r in T.POLY:
        assert all(abs(y+(1-B)*x)<Q('1.29') for x,y in zip(bern(c),bern(r)))
    gain=(1-B)/DT
    shift=gain+Q('1.29')/2
    assert gain>Q('1.29')/2
    # A single slow state is unobservable from a single quote.
    # With two s observations, opposite sensor endpoints keep the midpoint fixed.
    lower=2*gain*ERR_S+(1-B)*ERR_U
    upper=lower+(1+shift)*F.LOCAL
    assert upper<Q('6.402e-6') and upper+Q('1e-9')<MAX
    for sign in (-1,1):
        previous=-sign*ERR_S
        current=sign*ERR_S
        command=-sign*ERR_U
        delta=(current-previous)/DT-command
        h0=(1+B)*delta
        h1=(1-B)*delta
        assert h1==sign*lower
        assert energy(quiet_metric(),previous,h0)<T.REST_S**2
        assert energy(quiet_metric(),current,h1)<T.REST_S**2
    # A high-precision internal addressed read, distinct from the external output.
    spill=(1+Q('2e-9'))**32-1
    read=ERR_SLOT+(Q('.56')+ERR_SLOT)*spill
    assert read+Q('1e-8')<ERR_S
    assert ERR_SLOT+(Q('.61')+ERR_SLOT)*spill<Q('9.4e-7')
    mask=(1+Q('1e-9'))**32-1
    assert Q('.53')*(1+mask)<Q('.55')
    assert Q('.53')*mask+T.WRITE_ERROR<T.NOISE<ERR_U
    return dict(error_lower_exact=str(lower),error_upper_exact=str(upper),
                error_upper=float(upper),addressed_read_error=float(read))


def check():
    rng=np.random.default_rng(2027)
    n=4096
    s=rng.uniform(-.56,.56,n)
    h=rng.uniform(-.002,.364,n)
    u=rng.uniform(-.52,.52,n)
    maximum=0.
    for i,j,k,l,m in product((-1,1),repeat=5):
        t,y=step(s,h,u+k*float(ERR_U),.45,1.)
        now=t+l*float(F.LOCAL)+j*float(ERR_S)
        prev=s+i*float(ERR_S)
        actual=y+m*float(F.LOCAL)
        lo,hi=interval(prev,now,u)
        assert np.all(lo-1.e-13<=actual) and np.all(hi+1.e-13>=actual)
        maximum=max(maximum,float(abs(actual-estimate(prev,now,u)).max()))
    assert maximum<6.402e-6
    return dict(conditions=n,sign_combinations=32,observations=32*n,max_error=maximum)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions are required')
    data=dict(proof=proof(),replay=check())
    path=Path(__file__).with_suffix('.json')
    if '--write' in sys.argv:
        path.write_text(json.dumps(data,indent=2)+'\n')
    else:
        old=json.loads(path.read_text())
        assert abs(old['replay']['max_error']-data['replay']['max_error'])<1.e-13
        old['replay']['max_error']=data['replay']['max_error']
        assert data==old
    print(json.dumps(data,sort_keys=True))
