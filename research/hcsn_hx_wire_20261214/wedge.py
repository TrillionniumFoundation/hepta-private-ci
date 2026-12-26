"""A continuously moving common boundary. Brownian wedge survival and adjoint."""
import json
import numpy as np
from scipy.special import erf, ive
from scipy.interpolate import CubicHermiteSpline
from time import perf_counter

import flow

SIGMA, T = .3, 2.
L = SIGMA*np.sqrt(T)


def pressure(x, rho, modes=64):
    """Joint hit probability, derivative wrt common initial margin, equal start."""
    if not -1 < rho < 1:
        raise ValueError("singular diffusion")
    alpha = np.arccos(-rho)
    scale = L*np.sin(alpha/2)
    x = np.asarray(x,dtype=float)
    q = np.maximum(0,x)/scale
    z = q*q/4
    p, dp = np.zeros_like(q), np.zeros_like(q)
    for j in range(modes):
        n = 2*j+1
        nu = n*np.pi/alpha
        a = ive((nu-1)*.5,z)
        b = ive((nu+1)*.5,z)
        weight = (-1)**j*np.sqrt(2/np.pi)/n
        p += weight*q*(a+b)
        dp += weight*nu*(a-b)
    return 1-p, -dp/scale


def bridge_bounds(rho,n,steps=128,seed=515):
    """Condition on joint grid points. Enclose the two-hit copula on each interval."""
    rng = np.random.default_rng(seed)
    acc = np.zeros(2)
    var = L**2/steps
    for i in range(0,n,2500):
        m = min(2500,n-i)
        traj = rng.normal(size=(m,steps,2))
        traj[:,:,1] = rho*traj[:,:,0]+np.sqrt(1-rho**2)*traj[:,:,1]
        end = .32+np.sqrt(var)*np.cumsum(traj,axis=1)
        np.maximum(end,0,out=end)
        sq = end.copy()
        sq[:,0] *= .32
        sq[:,1:] *= end[:,:-1]
        u,v = np.moveaxis(np.exp(-2*sq/var),2,0)
        acc[0] += (1-np.prod(1-np.maximum(u,v),axis=1)).sum()
        acc[1] += (1-np.prod(np.maximum(0,1-u-v),axis=1)).sum()
    return acc/n


def nodes(rho):
    if rho<=0: return flow._CALL.x
    return np.r_[0.,np.geomspace(2.**-28,1./16,22*64+1),flow._CALL.x[65:]]


def compiler(rho):
    grid = nodes(rho)
    p,dp = pressure(grid,rho)
    table = CubicHermiteSpline(grid,p,dp,extrapolate=False)
    delta = flow.P0-table(flow.D)
    def forces(x):
        z = np.maximum(0,x)
        # flow.run subtracts the original P0. The constant offset cancels.
        return flow._CALL(z),table(z)+delta,flow._CALL(z,1),table(z,1)
    return forces


def check():
    grid = np.linspace(0,5,513)
    rows = []
    n = 200000
    radius = np.sqrt(np.log(6/.001)/(2*n))
    for i,rho in enumerate([-.5,0.,.5]):
        p,d = pressure(grid,rho)
        p2,d2 = pressure(grid,rho,96)
        tail = max(np.max(abs(p-p2)),np.max(abs(d-d2)))
        z = grid/(np.sqrt(2)*L)
        err = None
        if rho<=0:
            s = 2*erf(z)-erf(2*z) if rho<0 else erf(z)**2
            err = float(np.max(abs(1-p-s)))
            if err>1e-11:
                raise ValueError("images")
        points = np.geomspace(.001,3,96)
        h = 1e-6
        fd = (pressure(points+h,rho)[0]-pressure(points-h,rho)[0])/(2*h)
        deriv = np.max(abs(fd-pressure(points,rho)[1]))
        if max(deriv,tail)>2e-7 or abs(d[0])>1e-15:
            raise ValueError([deriv,tail,d[0]])
        v,dx = pressure(.32,rho)
        lo,hi = bridge_bounds(rho,n,seed=513+i)
        if not lo-radius < v < hi+radius:
            raise ValueError("bracket")
        tic = perf_counter()
        forces = compiler(rho)
        cost = perf_counter()-tic
        mid = (nodes(rho)[1:]+nodes(rho)[:-1])/2
        ip = forces(mid)
        actual = pressure(mid,rho)
        shift = flow.P0-v
        rng = np.random.default_rng(16)
        par = flow.init("hx",8,16,10,rng)
        sample = rng.normal(size=(7,8,8))
        probe = rng.normal(size=(7,10))
        def model(data,grad=None):
            return flow.run("hx",par,data,grad,kernel=forces,input_grad=True)
        direction = rng.normal(size=sample.shape)
        adj = (model(sample,probe)[3]["dX"]*direction).sum()
        fd2 = ((model(sample+h*direction)[0]-model(sample-h*direction)[0])*probe).sum()/(2*h)
        if abs(fd2-adj)>2e-6: raise ValueError("network")
        rows.append(dict(rho=rho,active_probability=float(v),slope=float(dx),bridge=[lo,hi],
                         images_error=err,modes_change=tail,fd_error=deriv,
                         table_midpoints=[np.max(abs(ip[1]-shift-actual[0])),np.max(abs(ip[3]-actual[1]))],
                         table_build_s=cost,network_direction_error=abs(fd2-adj)))
    return dict(cases=rows,paths_per_case=n,radius=radius,steps=128)


if __name__=="__main__":
    print(json.dumps(check(),indent=2,allow_nan=False))
