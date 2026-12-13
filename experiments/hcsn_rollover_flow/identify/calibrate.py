"""Identify a shared endogenous coefficient and an unknown terminal self-loop."""
from .probe import (np,Cell,Moving,ACT,DT,GAIN,CENTER,Path,HERE,save,cyclic,identify)
from fractions import Fraction as F
from scipy.optimize import brentq


MAXIMUM=.008
X=np.array([ACT,-ACT,0.])
COEF=np.array([1.,-1.])/np.expm1(X[:2])


def bank(k):
    c=Moving(kappa=k)
    return c.values(c.b*np.exp(CENTER+X),1.)[[0,2,3]]/c.b


LEFT=bank(0.)
RIGHT=bank(MAXIMUM)


def local(k):
    a,m,n=LEFT+(RIGHT-LEFT)*(k/MAXIMUM)
    risk=1-m/n
    return (X-DT*(X*(1+.25*a/(1+a))+GAIN*(risk-risk[2])))[:2]


def signature(k):
    return COEF@local(k)


def derivative_bound(pieces=512):
    """Exact rational enclosure for the curve defined by binary64 anchor values."""
    anchors=[[list(map(F,row)) for row in endpoint] for endpoint in (LEFT,RIGHT)]
    c=list(map(F,COEF))
    c.append(-sum(c))
    terms=[]
    for j in range(3):
        a,m,n=[arr[j] for arr in anchors[0]]
        aa,mm,nn=[arr[j] for arr in anchors[1]]
        assert min(1+a,1+aa,n,nn)>0
        terms.extend([(-F(DT)*c[j]*F(X[j])*(aa-a)/4,1+a,aa-a),
                      (-F(DT)*F(GAIN)*c[j]*(m*nn-mm*n),n,nn-n)])
    bounds=[]
    for j in range(pieces):
        low=high=F(0)
        for num,base,slope in terms:
            x=num/(base+slope*F(j,pieces))**2
            y=num/(base+slope*F(j+1,pieces))**2
            low+=min(x,y)
            high+=max(x,y)
        bounds.append((low/F(MAXIMUM),high/F(MAXIMUM)))
    lower=min(p[0] for p in bounds)
    upper=max(p[1] for p in bounds)
    assert lower>0
    return float(lower),float(upper)


def recover(obs):
    # Intercept and slope of the actual sensor, including unknown gain and offset.
    m=obs[0]
    c=(obs[1]-obs[0])/np.expm1(ACT)
    if c==0:
        raise ValueError('constant terminal reading')
    fast=np.log1p((obs[2:]-m)/c)
    z=COEF@fast
    target=np.clip(z,signature(0),signature(MAXIMUM))
    k=brentq(lambda k:signature(k)-target,0,MAXIMUM,xtol=1.e-16)
    edge=(fast[0]-local(k)[0])/np.expm1(ACT)
    return k,edge,m,c,float(z)


def calibrate():
    floor,ceiling=derivative_bound()
    residual=max(np.max(abs(local(k)-Cell(k).local(X)[0][:2])) for k in np.linspace(0,MAXIMUM,33))
    assert residual<1.e-11
    w=cyclic()
    n=len(w)
    first=np.zeros((2,1,n))
    first[1,0,0]=ACT
    second=np.zeros((2,2,n))
    second[:,0,0]=X[:2]
    rows=[]
    for k in (.00001,.001,.004,.0075):
        true=Cell(k)
        # This affine output instrument is deliberately not disclosed to recover().
        read=lambda u:1.4*true.terminal(w,u)-7.
        obs=np.r_[read(first),read(second)]
        for eps in (0.,1.e-8,1.e-5):
            count=1 if eps==0. else 64
            kerrors=[];edge_errors=[];joint=''
            for seed in range(843,843+count):
                noisy=obs+np.random.default_rng(seed).uniform(-eps,eps,4)
                fitted,edge,m,c,z=recover(noisy)
                kerrors.append(abs(fitted-k))
                edge_errors.append(abs(edge-w[0,0]))
                assert abs(fitted-k)<=abs(signature(k)-z)/floor+1.e-13
            if eps==0.:
                assert max(kerrors)<1.e-10 and max(edge_errors)<1.e-9
                def sense(u):
                    center=(read(u)-m)/c
                    return center,center-1.e-10,center+1.e-10
                result=identify(n,sense,Cell(fitted),reference=True)
                assert len(result['solved'])==n
                joint=np.max(abs(result['point']-w))
                assert joint<1.e-7
            rows.append(dict(kappa=k,sensor_slope=(obs[1]-obs[0])/np.expm1(ACT),raw_noise=eps,
                             trials=count,min_slope=floor,max_slope=ceiling,
                             bank_error=residual,kappa_max=max(kerrors),loop_max=max(edge_errors),
                             joint_max=joint))
    assert Cell(0.).slope==0.
    return rows


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    out=p.parse_args().out
    out.mkdir(parents=True,exist_ok=True)
    rows=calibrate()
    save(out/'calibration.csv',rows)
    print('minimum derivative',rows[0]['min_slope'])
