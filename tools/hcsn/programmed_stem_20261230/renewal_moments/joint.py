"""Conditional moments of a declared finite-K law. Not observed model risk."""
import math
import numpy as np
from scipy.linalg import expm

R = .5
L = .75
FIRE = np.array([0.,-1,1,0])
REC = np.array([0.,1,0,1])
INVARIANT = np.array([0.,1,1,-1])


def check(ok, message):
    if not ok:
        raise ValueError(message)


def rates(x):
    """Re-evaluate the scalar drive formulas independently of stem.advance."""
    check(math.isfinite(x) and abs(x)<=1, 'normalized drive')
    z = .825 - x
    y = max(z,0.)
    e, u = math.exp(-y), -math.expm1(-y)
    c = (u*u*((469/2474)*(2+e)+(2944/11133)*(3+2*e+e*e))
         + (640/3711)*(y*math.exp(-4*y)-u))
    p = (1+3*y)*math.exp(-3*y)
    h = (.625+.5*y)*math.exp(-2*y) if z>=0 else 1-.375*math.exp(2*z)
    return (3*min(1.,max(0.,c))+9*p)/16, h


def coefficients(d,h):
    check(math.isfinite(d) and 0<=d<=.75 and math.isfinite(h) and 0<=h<=1,
          'frozen coefficients')
    M = np.array([[-L,L*h/4,0,0], [0,-R-h,0,0], [0,h,0,0], [0,-R,0,0]])
    v = np.array([L*d,R,0.,R])
    D0 = R*np.outer(REC,REC)
    D1 = h*np.outer(FIRE,FIRE)-D0
    return M,v,D0,D1


def segment(d,h,t):
    """Return T,u,W0,W1.  Covariance innovation is (W0+a0*W1)/K."""
    check(math.isfinite(t) and 0<=t<=1e6, 'duration')
    M,v,D0,D1 = coefficients(d,h)
    H = np.zeros((21,21))
    H[1:5,0], H[1:5,1:5] = v,M
    H[5:,0] = D0.ravel()
    H[5:,2] = D1.ravel()
    H[5:,5:] = np.kron(M,np.eye(4))+np.kron(np.eye(4),M)
    A = expm(t*H)
    check(np.isfinite(A).all(), 'moment exponential')
    return (A[1:5,1:5].copy(), A[1:5,0].copy(),
            A[5:,0].reshape(4,4).copy(), A[5:,2].reshape(4,4).copy())


def step(op,m,C,K):
    """Input covariance must come from a feasible law. Basic checks are necessary only."""
    check(type(K) is int and K>0, 'positive integer K')
    m,C = np.asarray(m,float),np.asarray(C,float)
    check(m.shape==(4,) and C.shape==(4,4) and np.isfinite(m).all()
          and np.isfinite(C).all(), 'input')
    eps = 1.e-10
    check(min(m)>=-eps and max(m[:2])<=1+eps and np.max(abs(C-C.T))<=eps
          and np.linalg.eigvalsh(C).min()>=-eps, 'input moments')
    check(C[0,0]<=m[0]*(1-m[0])+eps and C[1,1]<=m[1]*(1-m[1])+eps,
          'bounded state variance')
    frac = K*m[1]-math.floor(K*m[1])
    check(C[1,1] >= frac*(1-frac)/K**2-eps, 'ready lattice variance')
    T,u,W0,W1 = op
    return T@m+u, T@C@T.T+(W0+m[1]*W1)/K


def residual(op,m,C,next_C):
    """Diagnostic only. No identification if innovation energy vanishes."""
    T,_,W0,W1 = op
    W = W0 + m[1]*W1
    D = next_C-T@C@T.T
    n = float(np.linalg.norm(W))
    check(n>1.e-12, 'no resolved innovation')
    inv = float((D*W).sum())/n**2
    misfit = float(np.linalg.norm(D-inv*W))
    return inv,misfit,n


def history(ops,K,m=None,C=None):
    """All 4x4 time blocks. State order is boundary, ready, firing, recovery."""
    m = np.array([.375,1.,0.,0.]) if m is None else np.array(m,float)
    C = np.zeros((4,4)) if C is None else np.array(C,float)
    n = len(ops)
    means = np.empty((n+1,4))
    blocks = np.zeros((n+1,4,n+1,4))
    means[0], blocks[0,:,0,:] = m,C
    for i,op in enumerate(ops,1):
        m,C = step(op,m,C,K)
        means[i],blocks[i,:,i,:] = m,C
        lag = op[0] @ blocks[i-1,:,:i,:].reshape(4,4*i)
        blocks[i,:,:i,:] = lag.reshape(4,i,4)
        blocks[:i,:,i,:] = lag.T.reshape(i,4,4)
    return means,blocks


def theta_weights(dt,rates,weights):
    """Map sampled boundary endpoints to a zero-initialized theta readout."""
    dt = np.asarray(dt,float)
    check(dt.ndim==1 and np.isfinite(dt).all() and dt.min()>=0, 'theta duration')
    gains = -np.expm1(-np.outer(dt,rates))
    modes = np.zeros((len(dt), len(rates)))
    read = np.zeros((len(dt),len(dt)))
    for i,g in enumerate(gains):
        modes *= (1-g)
        modes[i] += g
        read[i] = modes @ weights
    return read
