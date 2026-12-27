"""Floating point proposals only. witness.bound recomputes the guarantee with integers."""
import numpy as np
from .witness import WEIGHT,MASS,UNIT,Q,bound


def lift(k):
    return np.vstack((np.eye(k-1),-np.ones(k-1)))


def rounded(x,scale):
    v = np.maximum(x,0)
    v = v/v.sum()*scale
    y = list(map(int,np.floor(v)))
    order = sorted(range(len(y)),key=lambda k:(y[k]-v[k],k))
    for i in order[:scale-sum(y)]:
        y[i] += 1
    return y


def newton(x,c,fun,depth=10):
    """Minimize c*x with affine or concave quadratic positive slacks."""
    for j in range(depth+1):
        mu = 10.**(-j)
        for iteration in range(48):
            gap,jac,curv = fun(x,True)
            r = mu/gap
            g = c-r @ jac
            h = jac.T @ ((r/gap)[:,None]*jac)
            if curv is not None:
                h += np.einsum("s,sij->ij",r[:len(curv)],curv)
            try:
                step = np.linalg.solve(h,-g)
            except np.linalg.LinAlgError:
                break
            dec = -g @ step
            if not np.isfinite(dec) or dec<mu*1e-9:
                break
            size = 1.
            for _ in range(60):
                trial = x+size*step
                other = fun(trial,False)
                if other.min()>0:
                    movement = (trial-x) @ c - mu*np.log(other/gap).sum()
                    if movement<=-dec*size/8:
                        x = trial
                        break
                size *= .5
            else:
                break
    return x


def quadratics(frames,mode):
    g = np.array([m for b,m in frames],dtype=float)/(Q*Q)
    n = len(g)
    b = np.array([v for v,m in frames],dtype=float)/UNIT
    constant = g[:,:,3,3].sum(axis=1)-b
    shape = (n,24,24)
    h = np.zeros(shape)
    if mode=="average":
        a = lift(4)
        terms = 2*(a.T @ g @ a)
        for k in range(8):
            h[:,3*k:3*k+3,3*k:3*k+3] = terms[:,k]
        linear = 2*(g[:,:,:3,3]-g[:,:,3:4,3])
    else:
        diag = np.diagonal(g,axis1=2,axis2=3)
        linear = diag[:,:,:3]-diag[:,:,3:4]
    return constant,linear.reshape(n,24),h


def costs(q,z):
    v,l,h = q
    a = h @ z
    return v+(l+a/2) @ z,l+a


def primal(q):
    basis = np.kron(np.eye(8),lift(4))
    origin = np.tile([0.,0.,0.,1.],8)
    jac0 = np.column_stack((basis,np.zeros(32)))
    def slack(x,deriv):
        z,t = x[:-1],x[-1]
        cost,grad = costs(q,z)
        v = np.r_[t-cost,origin+basis @ z]
        if not deriv:
            return v
        return v,np.vstack((np.column_stack((-grad,np.ones(len(cost)))),jac0)),curv
    h = q[2]
    curv = np.pad(h,((0,0),(0,1),(0,1)))
    z = np.full(24,.25)
    start = np.r_[z,costs(q,z)[0].max()+1]
    v = newton(start,np.eye(25)[-1],slack)
    raw = (origin+basis @ v[:-1]).reshape(8,4)
    return [rounded(r,WEIGHT) for r in raw]


def dual(q,weights):
    """Minimize the maximum of the weighted sum of affine gain tangents."""
    z = np.array(weights,dtype=float)[:,:3].reshape(-1)/WEIGHT
    loss,gradient = costs(q,z)
    slope = np.pad(-gradient.reshape(len(loss),8,3),((0,0),(0,0),(0,1))).reshape(len(loss),32)
    offset = gradient @ z-loss
    n = len(loss)
    if n==1:
        return [MASS]
    basis = lift(n)
    bottom = np.vstack((np.zeros((n,8)),np.repeat(np.eye(8),4,axis=0)))
    terms = np.vstack((np.eye(n),-slope.T))
    jac = np.column_stack((terms @ basis,bottom))
    fixed = terms[:,-1]
    def slack(x,deriv):
        v = fixed+jac @ x
        return (v,jac,None) if deriv else v
    z = np.full(n-1,1/n)
    t = slope.mean(axis=0).reshape(8,4).max(axis=1)+1
    x = newton(np.r_[z,t],np.r_[offset @ basis,np.ones(8)],slack)
    return rounded(np.eye(n)[-1]+basis @ x[:n-1],MASS)


def propose(frames,mode):
    q = quadratics(frames,mode)
    weights = primal(q)
    pressure = dual(q,weights)
    return bound(frames,mode,weights,pressure)
