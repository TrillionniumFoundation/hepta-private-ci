"""Terminal Bayes decision for the specified 24-world symmetric clock law.
Public input: only unpadded ±1 rows, width 32 or 96. No family labels.
"""
from functools import lru_cache
import numpy as np

LENGTHS=(32,96)
ERROR=2.e-13
NAMES=tuple('p%d_h%d'%(p,h) for p in (13,16,19) for h in (0,1,4))+(
    'forced_switch','hazard_shift','reliability_shift')


def _check(ok,label):
    if not ok:
        raise ValueError(label)


def _valid(x):
    a=np.asarray(x)
    _check(a.ndim==2 and a.shape[1] in LENGTHS and a.dtype.kind in 'iuf'
           and np.all((a==-1)|(a==1)),'unpadded [batch,32 or 96] signs')
    return a


def _controls(n,t):
    # p as a numerator over 20, hazard as a numerator over 32, t is zero based.
    pairs=[(p,h) for p in (13,16,19) for h in (0,1,4)]
    pairs.extend([(16,32 if t==3*n//4 else 0),(16,8 if t>=n//2 else 0),
                  (12 if t>=n//2 else 19,1)])
    return pairs


@lru_cache(maxsize=6)
def _tables(n):
    # W[time][observed sign index][branch] -> two-by-two nonnegative integer update.
    return tuple(tuple(tuple(((32-h)*a,h*a,h*(20-a),(32-h)*(20-a))
            for p,h in _controls(n,t)
            for a in [p if plus else 20-p]) for plus in (0,1)) for t in range(n))


class Circuit:
    """Exact integer streaming state. Query after n observations."""
    def __init__(self,n):
        _check(type(n) is int and n in LENGTHS,'length')
        self.n=n
        self.t=0
        self.positive=[1]*12
        self.negative=[1]*12

    def feed(self,s):
        _check(self.t<self.n and type(s) is int and s in (-1,1),'event')
        row=_tables(self.n)[self.t][int(s==1)]
        u,v=self.positive,self.negative
        for k,(a,b,c,d) in enumerate(row):
            p,q=u[k],v[k]
            u[k],v[k]=a*p+b*q,c*p+d*q
        self.t+=1

    def ratio(self):
        _check(self.t==self.n,'unfinished')
        p,q=sum(self.positive),sum(self.negative)
        return p,p+q


def _integer(row):
    u,v=[1]*12,[1]*12
    for kernels,o in zip(_tables(len(row)),row):
        for k,(a,b,c,d) in enumerate(kernels[int(o==1)]):
            p,q=u[k],v[k]
            u[k],v[k]=a*p+b*q,c*p+d*q
    return u,v


def exact_ratio(row):
    """Return exact Python integer numerator and denominator, common factors allowed."""
    x=_valid(np.asarray(row)[None])[0]
    u,v=_integer(x)
    p=sum(u)
    return p,p+sum(v)


def _masses(x):
    n,t=x.shape
    u=np.ones((n,12))
    v=np.ones((n,12))
    for j,control in enumerate(_tables(t)):
        weights=np.asarray(control,dtype=np.float64)
        coeff=weights[(x[:,j]==1).astype(np.int8)]
        u,v=(coeff[:,:,0]*u+coeff[:,:,1]*v,coeff[:,:,2]*u+coeff[:,:,3]*v)
    return u,v


def _summary(x,u,v):
    a=u.sum(1)
    b=v.sum(1)
    p=a/(a+b)
    for i in np.flatnonzero(abs(p-.5)<=ERROR):
        up,dn=_integer(x[i])
        z=sum(up)
        p[i]=z/(z+sum(dn))
    return p


def predict(x,*,exact=False):
    """P(last latent sign is positive | entire row and known length).

    Default evaluation is float64, with integer recomputation near the tie.
    exact=True divides the exact integers for every row, then returns float64.
    Use decide for a certified sign even when the rounded probability is 0.5.
    """
    x=_valid(x)
    if exact:
        return np.array([a/b for a,b in map(exact_ratio,x)],dtype=np.float64)
    return _summary(x,*_masses(x))


def decide(x):
    """Bayes signs ±1, with exact ties assigned to -1."""
    x=_valid(x)
    p=predict(x)
    y=np.where(p>.5,1,-1).astype('i1')
    for i in np.flatnonzero(abs(p-.5)<=ERROR):
        a,b=exact_ratio(x[i])
        y[i]=1 if 2*a>b else -1
    return y


def inspect(x):
    """Posterior by possible process, integrated probability and pointwise value of knowing it."""
    x=_valid(x)
    u,v=_masses(x)
    joint=u+v
    total=joint.sum(1)
    p=_summary(x,u,v)
    r=np.minimum(p,1.-p)
    with_label=np.minimum(u,v).sum(1)/total
    return dict(positive=p,conditional=u/joint,model_mass=joint/total[:,None],
                blind_risk=r,known_process_risk=with_label,information_gain=r-with_label)


def protect(x,old,*,rule='unanimous'):
    """Correct old ±1 signs using only x. Never infer a sign from a missing old action.
    'unanimous' protects each component in posterior expectation conditional on x.
    'mixture95' instead limits expected harm under the stated mixture on switched rows.
    """
    x=_valid(x)
    y=np.asarray(old)
    _check(y.shape==(len(x),) and y.dtype.kind in 'iuf' and np.all((y==1)|(y==-1)),'old signs')
    q=inspect(x)
    agree=np.where(y[:,None]>0,1.-q['conditional'],q['conditional'])
    if rule=='unanimous':
        change=agree.min(1)>.5+ERROR
    elif rule=='mixture95':
        change=np.where(y>0,1.-q['positive'],q['positive'])>.95+ERROR
    else:
        raise ValueError('correction rule')
    return np.where(change,-y.astype('i1'),y).astype('i1')
