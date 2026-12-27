"""First quote bearing a differentiable signed score, paired with a persistent sign."""
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

import numpy as np
from implicit.cell import R0, step, prescribe


def proof():
    from implicit.tube import A, MU, POLY, R0 as r, field, bern, smooth, certificate
    certificate()
    smooth()
    hi=Q(0)
    for _,_,dc,dr in POLY:
        hi=max(hi,1+A*max(bern(dc))+MU*max(bern(dr)))
    assert hi < Q("1.3")
    m=-Q(".13")
    c,risk,_,_=field(m)
    u=m/A+c+MU/A*(risk-r)
    assert u<Q("-.52")
    # exp(-.26) >= 1-.26+.26**2/2-.26**3/6 > .77
    a=-2*m
    assert 1-a+a*a/2-a**3/6>Q(".77")
    # Coarse clipping extends the working range to [-.25,.04].
    d=hi/(2*A*Q(".75"))
    assert d<4
    eps=Q("1e-13")
    peak=8*(Q(1,120)+eps)
    assert peak<Q(".067")
    # P' > .895, p=0 corresponds to s=0. exp(s)-1 <= |s|/(1-|s|).
    size=2*A*peak/Q(".895")
    assert size/(1-size)+eps<Q(".04")
    return dict(upper_p_prime=float(hi),inverse_at_left=float(u),
                raw_inverse_lipschitz=float(d),per_lane_bound=4)


def encode(z,scale,seam):
    t=np.clip(.5+.5*z/seam,0.,1.)
    w=t*t*(3.-2.*t)
    p=-.5+scale*z
    assert np.max(abs(p+.5))<=.02
    return np.stack((w*p,(1.-w)*p),axis=-1)


def transmit(z,scale,seam=.02,bits=0):
    drive=encode(z,scale,seam)
    s,h=step(np.zeros_like(drive),R0,drive,.45,1.)
    raw=np.expm1(s)
    assert raw.min()>-.23 and raw.max()<=1e-13
    if bits:
        step_size=.25/(2**bits-1)
        assert np.min(raw)>=-.25 and np.max(raw)<=1.e-14
        raw=np.round(raw/step_size)*step_size
    u,_=prescribe(0.,R0,np.log1p(raw),.45,1.)
    return (u.sum(-1)+.5)/scale


def bound(steps,scale,bits,pair=True):
    radius=steps*8*.125/(2**bits-1)*(np.sqrt(2) if pair else 1.)
    assert radius<=.003
    return radius/scale


def smoke():
    z=np.r_[np.linspace(-3.,3.,101),np.linspace(-.0202,.0202,67),-.02,.02]
    scale=.005
    err=float(np.max(abs(transmit(z,scale)-z)))
    slope=(transmit(z+1e-5,scale)-transmit(z-1e-5,scale))/2e-5
    derivative=float(abs(slope-1).max())
    assert err<1.e-11 and derivative<2.e-6
    for bits in (16,20,24):
        assert np.max(abs(transmit(z,scale,bits=bits)-z))<bound(1,scale,bits,False)
    # Let the same cells continue autonomously, without injecting new data.
    drive=encode(z,scale,.02)
    s,h=step(np.zeros_like(drive),R0,drive,.45,1.)
    up=np.zeros_like(drive,dtype=int)
    down=up.copy()
    for i in range(2,560):
        tail,slow=step(s,h,0.,.45,1.)
        if i>103:
            up+= (s<-.05)&(tail>=-.05)
            down+= (s>=-.05)&(tail<-.05)
        s,h=tail,slow
    mask=abs(z)>=.02
    fire=np.column_stack((z>=.02,z<=-.02))
    quiet=(~fire)&mask[:,None]
    assert np.all(up[fire]>=3) and np.all(down[fire]>=3)
    assert np.all(up[quiet]==0) and np.all(down[quiet]==0)
    return dict(scores=len(z),routed=int(mask.sum()),min_up=int(up[fire].min()),
                min_down=int(down[fire].min()),error=err,derivative_error=derivative)


if __name__=="__main__":
    assert __debug__
    data=dict(proof=proof(),probe=smoke())
    path=Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        path.write_text(json.dumps(data,indent=2)+"\n")
    old=json.loads(path.read_text())
    assert old["proof"]==data["proof"]
    for k in ("scores","routed","min_up","min_down"):
        assert old["probe"][k]==data["probe"][k]
    print(data)
