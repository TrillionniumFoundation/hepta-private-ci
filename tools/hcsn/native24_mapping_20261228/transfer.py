"""Numerical subrecord arithmetic for the pinned two-cell, five-point Neuron model."""
import numpy as np

POINTS = np.array([[0.,0.],[1.,0.],[0.,1.],[1.,1.],[2.,0.]])


def upper(mu):
    """Thomas reduction. Earlier RHS values vanish and we only require the 12th bin."""
    mu = np.asarray(mu,dtype=np.float64)
    if not np.isfinite(mu).all() or (np.abs(mu)>1).any():
        raise ValueError("drift outside test domain")
    dx = 4./24.
    d = .65**2/(2.*dx*dx)
    left = d+np.maximum(-mu,0.)/dx
    right = d+np.maximum(mu,0.)/dx
    main = left+right
    pivot = main+d
    tail = []
    for i in range(1,24):
        base = main+d if i==23 else main
        pivot = base+(-left/pivot)*right
        if 11<=i<23:
            tail.append(pivot)
    a = (right+d)/pivot
    for v in reversed(tail):
        a = (right*a)/v
    if not ((a>0)&(a<1)).all():
        raise ArithmeticError("invalid first passage")
    return a


def response(eta):
    return upper(-.15+.8*np.tanh(eta))


def terminal(a,b):
    ab = a*b
    return ab/((1.-a)+ab)


def same(eta):
    p = response(eta)
    return terminal(p,p)


def check(weights):
    if (weights.ndim!=3 or weights.shape[1:]!=(2,3) or not len(weights) or
            weights.dtype.kind!='f' or not (np.abs(weights)<=3.).all()):
        raise ValueError("bounded (n,2,3) parameters required")


def encode(weights):
    check(weights)
    return weights.astype('>f8').tobytes()


def decode(raw,n):
    if type(n) is not int or n<=0 or type(raw) is not bytes or len(raw)!=48*n:
        raise ValueError("numerical subrecords only")
    w = np.frombuffer(raw,dtype='>f8').astype(float).reshape(n,2,3)
    check(w)
    return w


def grid(w):
    check(w)
    b,u,v = np.moveaxis(w.astype(float),-1,0)
    eta = (b[...,None]+u[...,None]*POINTS[:,0])+v[...,None]*POINTS[:,1]
    a = response(eta)
    return terminal(a[:,0],a[:,1])


def extension(w,x):
    """Counterfactual extension only. The native runtime has no such input."""
    check(w)
    if x.shape!=(len(w),2) or not np.isfinite(x).all():
        raise ValueError("coordinates")
    b,u,v = np.moveaxis(w.astype(float),-1,0)
    a = response((b+u*x[:,0,None])+v*x[:,1,None])
    return terminal(a[:,0],a[:,1])


def inverse(target,offset):
    """Solve q(offset+c)=target for a single bounded coefficient c per target."""
    target,offset = np.broadcast_arrays(np.asarray(target,float),np.asarray(offset,float))
    if not ((target>=0)&(target<=1)&np.isfinite(offset)).all():
        raise ValueError("target domain")
    l = np.full(target.shape,-3.)
    h = -l
    below,above = target<same(offset+l),target>same(offset+h)
    for _ in range(52):
        mid = (l+h)*.5
        small = same(offset+mid)<target
        l,h = np.where(small,mid,l),np.where(small,h,mid)
    return np.where(below,-3.,np.where(above,3.,(l+h)*.5)),below|above


def calibrated(y):
    if y.ndim!=2 or y.shape[1]!=3 or not len(y):
        raise ValueError("three anchors")
    b,s = inverse(y[:,0],0.)
    uv,t = inverse(y[:,1:],b[:,None])
    return np.column_stack((b,uv)),np.column_stack((s,t))


def retarget(cell,x,current):
    if cell.shape!=(len(x),3) or x.shape!=(len(cell),2) or current.shape!=(len(cell),):
        raise ValueError("alignment")
    offset = cell[:,1]*x[:,0]+cell[:,2]*x[:,1]
    b,s = inverse(current,offset)
    return np.column_stack((b,cell[:,1:])),s
