"""Two latent diffusions with a shared, state-dependent slope at t=1.

An exact two-stage integral plus quadrature, gradients and independent bridge
checks. This auxiliary problem is distinct from the trained deterministic map.
"""
import json
import numpy as np
from scipy.special import log_ndtr, ndtr, roots_legendre

SD = .3
X = .32
MU = .08 - .04 - SD**2/2
WIDTH = .25


def survive(z, speed):
    drift = MU-speed
    image = np.exp(log_ndtr((drift-z)/SD) - 2*drift*z/SD**2)
    return ndtr((z+drift)/SD)-image, -2*z/SD**2 * image


def grid(n, left):
    u, w = roots_legendre(n)
    z = left + (u+1)*(3-left)/2
    density = np.exp(-.5*((z-X-MU)/SD)**2)/(SD*np.sqrt(2*np.pi))
    q = density*w*(3-left)/2
    if left == 0.:
        q *= -np.expm1(-2*X*z/SD**2)
    return z, q


def rule(z1, z2):
    return np.tanh(((z1+z2)/2-X)/WIDTH)


def evaluate(gamma,n):
    z,w = grid(n,0.)
    other,raw = grid(n,-3.)
    z1 = z[:,None]
    gain = rule(z1,z[None,:])
    s1, ds1 = survive(z1, gamma*gain)
    both = w@(s1*s1.T)@w
    deriv = -2*(w@(ds1*gain*s1.T)@w)
    g = rule(z1,other[None,:])
    single = w@survive(z1,gamma*g)[0]@raw
    return np.array([1-both, deriv, 1-single, 1-single**2, single**2-both])


def bridge(gamma, n, seed):
    """Sample the two integer-time endpoints and integrate over both bridges."""
    rng = np.random.default_rng(seed)
    estimate = np.zeros(2)
    for start in range(0,n,50000):
        z = X+MU+SD*rng.normal(size=(min(n-start,50000),2))
        speed = gamma*rule(z[:,0],z[:,1])
        end = z+MU-speed[:,None]+SD*rng.normal(size=z.shape)
        s = (-np.expm1(-2*X*np.maximum(z,0.)/SD**2)
             * -np.expm1(-2*np.maximum(z,0.)*np.maximum(end,0.)/SD**2))
        estimate += [(1-s.prod(axis=1)).sum(),(1-s.mean(axis=1)).sum()]
    return estimate/n


def main():
    n = 1000000
    slopes = [-.6,-.3,0.,.3,.6]
    eps = np.sqrt(np.log(2*len(slopes)*2/.001)/(2*n))
    out = dict(trials=n, simultaneous_hoeffding_halfwidth=eps, cases=[])
    for i,gamma in enumerate(slopes):
        vals = evaluate(gamma,240)
        low = evaluate(gamma,120)
        h = 1e-5
        fd = (evaluate(gamma+h,240)[0]-evaluate(gamma-h,240)[0])/(2*h)
        mc = bridge(gamma,n,932245+i)
        if max(abs(vals-low))>1e-9 or abs(fd-vals[1])>2e-8 or max(abs(mc-vals[[0,2]]))>eps:
            raise ValueError((gamma,vals,low,fd,mc))
        out["cases"].append(dict(gamma=gamma, joint_hit=vals[0], derivative=vals[1],
                                 marginal_hit=vals[2], naive=vals[3], discrepancy=vals[4],
                                 bridge=mc.tolist(), fd_error=abs(fd-vals[1]),
                                 grid_delta=max(abs(vals-low))))
    if abs(out["cases"][2]["discrepancy"])>1e-12:
        raise AssertionError("independence at zero gain")
    print(json.dumps(out,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
