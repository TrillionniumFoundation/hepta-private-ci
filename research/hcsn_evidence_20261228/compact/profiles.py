"""Alternative Native24 drive profiles. Only numerical subrecords are encoded."""
from fractions import Fraction
from hashlib import sha256

import numpy as np

from tools.hcsn.native24_mapping_20261228.transfer import POINTS, response, terminal

CONTEXTS = np.vstack((POINTS, [[2.,1.], [0.,2.], [1.,2.], [2.,2.], [3.,0.], [3.,1.]]))


def inside(u, v):
    """Strict open disk, including where rounded squared distance equals one."""
    return Fraction(float(u))**2 + Fraction(float(v))**2 < 1


def support(xy):
    if xy.ndim != 2 or xy.shape[1] != 2 or not np.isfinite(xy).all():
        raise ValueError('finite xy')
    n = len(xy)
    which = np.zeros(n, dtype=int)
    phi = np.zeros(n)
    center = np.zeros(n, dtype=bool)
    for j, c in enumerate(POINTS):
        ids = np.flatnonzero(((xy > c-.25) & (xy < c+.25)).all(axis=1))
        u,v = (4.*np.abs(xy[ids]-c)).T
        yes = np.fromiter((inside(a,b) for a,b in zip(u,v)), dtype=bool, count=len(ids))
        chosen = ids[yes]
        if which[chosen].any():
            raise ArithmeticError('overlap')
        which[chosen] = j+1
        center[ids] = (u == 0.) & (v == 0.)
        tail = np.clip(1.-(u*u+v*v), 0., 1.)
        phi[chosen] = ((tail*tail)*tail)[yes]
    return which,phi,center


def compact_a(w, region):
    which,phi,center = region
    a = w[:,0]
    node = w[np.arange(len(w)),which]
    blend = (1.-phi)*a + phi*node
    bounded = np.clip(blend, np.minimum(a,node), np.maximum(a,node))
    return np.where(which == 0, a, np.where(center, node, bounded))


def polynomial_a(w, x, y):
    a,b,c,d,e,f = w[:,:6].T
    return ((((a+b*x)+c*y)+d*(x*y))+e*(x*x))+f*((x*x)*y)


def affine(buv, x, y):
    b,u,v = buv.T
    return (b+u*x)+v*y


def drive(a,b):
    if not (np.isfinite(a).all() and np.isfinite(b).all()):
        raise ValueError('nonfinite drive')
    return terminal(response(a), response(b))


def current(w, xy, region):
    return drive(compact_a(w, region), affine(w[:,6:], *xy.T))


def grid(w, compact):
    # Five centers return nodal bits, all remaining grid points lie off support.
    values = []
    for j,(x,y) in enumerate(CONTEXTS):
        if compact:
            a = w[:,j+1 if j < len(POINTS) else 0]
        else:
            a = polynomial_a(w, x, y)
        values.append(drive(a, affine(w[:,6:], x, y)))
    return np.column_stack(values)


def check(w):
    if (w.ndim != 2 or w.shape[1] != 9 or not len(w) or w.dtype.kind != 'f'
            or not (np.abs(w) <= 3.).all()):
        raise ValueError('nine finite bounded parameters')


def encode(w):
    check(w)
    return w.astype('>f8').tobytes()


def decode(raw,n):
    if type(n) is not int or n <= 0 or type(raw) is not bytes or len(raw) != 72*n:
        raise ValueError('numerical records')
    w = np.frombuffer(raw,dtype='>f8').astype(float).reshape(n,9)
    check(w)
    return w


def solve_a(t):
    if not ((t >= 0.) & (t <= 1.)).all():
        raise ValueError('target')
    b = response(3.)
    lo = np.full(t.shape,-3.)
    hi = -lo
    below,above = t < terminal(response(-3.), b), t > terminal(b, b)
    for _ in range(52):
        mid = (lo+hi)*.5
        small = terminal(response(mid), b) < t
        lo,hi = np.where(small,mid,lo),np.where(small,hi,mid)
    return np.where(below,-3.,np.where(above,3.,(lo+hi)*.5)),below|above


def compact_weights(drives, desired, region):
    which,phi,_ = region
    n = len(drives)
    node = drives[np.arange(n), np.maximum(0,which-1)]
    a0 = np.divide(desired-phi*node, 1.-phi, out=node.copy(), where=(phi != 1.))
    w = np.zeros((n,9))
    w[:,0] = np.clip(a0,-3.,3.)
    w[:,1:6] = drives[:,:5]
    w[:,6] = 3.
    return w, int((w[:,0] != a0).sum())


def polynomial_weights(drives):
    z,u,v,p,q,r = drives.T
    a4 = ((q-2.*u)+z)*.5
    a1 = (u-z)-a4
    a2 = v-z
    a5 = (((r-2.*p)+v)*.5)-a4
    a3 = ((p-v)-(a4+a5))-a1
    w = np.zeros((len(z),9))
    w[:,:6] = np.column_stack((z,a1,a2,a3,a4,a5))
    w[:,6] = 3.
    return np.clip(w,-3.,3.), int((np.abs(w)>3.).sum())


def linked_weights(theta, compact):
    w = np.zeros((len(theta),9))
    w[:,:6 if compact else 1] = .25
    w[:,6:] = theta
    return w


class Link:
    """A new external readout. This is NOT a V1 terminal probability."""
    def __init__(self, quadratic=False):
        t = np.linspace(0.,1.,16385)
        z = np.unique(np.append(t*t if quadratic else t, np.arctanh(.15/.8)))
        q = drive(.25,z)
        if not (np.diff(q)>0).all():
            raise ArithmeticError('non-monotone knots')
        self.z,self.q = z,q
        raw = np.column_stack((q,z)).astype('>f8').tobytes()
        self.info = dict(knots=len(q), bytes=len(raw), sha256=sha256(raw).hexdigest())

    def __call__(self,q):
        if not (np.isfinite(q).all() and (q>=0.).all() and (q<=1.).all()):
            raise ValueError('probability')
        return np.interp(q, self.q, self.z)

    def encode(self):
        return np.column_stack((self.q,self.z)).astype('>f8').tobytes()

    @classmethod
    def decode(cls,raw):
        if type(raw) is not bytes or len(raw) != 16386*16:
            raise ValueError('table size')
        obj = cls.__new__(cls)
        obj.q,obj.z = np.frombuffer(raw,dtype='>f8').astype(float).reshape(-1,2).T
        if not (np.isfinite(obj.q).all() and np.isfinite(obj.z).all() and
                (np.diff(obj.q)>0).all() and (np.diff(obj.z)>0).all() and
                0 < obj.q[0] < obj.q[-1] < 1 and obj.z[0] == 0. and obj.z[-1] == 1.):
            raise ValueError('table order or range')
        obj.info = dict(knots=len(obj.q), bytes=len(raw), sha256=sha256(raw).hexdigest())
        return obj
