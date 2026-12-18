"""Batched gain interpolation and pathwise BP through a stochastic state update."""
import numpy as np
from scipy.interpolate import CubicHermiteSpline,CubicSpline
from continuous import readout


class Table:
    def __init__(self,solver,n=9,xmax=3.2,stride=2):
        self.c = solver.c
        self.g = np.linspace(0.,.6,n)
        sol = [solver.solve(g) for g in self.g]
        self.boundary = CubicHermiteSpline(self.g,[p['B'] for p in sol],[p['Bg'] for p in sol])
        idx = np.where(solver.x<=xmax)[0][::stride]
        self.x = solver.x[idx]
        def grid(keys):
            return np.array([np.stack([p[k][idx] for k in keys],axis=-1) for p in sol])
        E,dE = grid(('E','E2')),grid(('Ex','E2x'))
        E[:,0],dE[:,0] = 0.,0.
        hx = CubicHermiteSpline(self.x,E,dE,axis=1)
        cg = CubicSpline(self.g,hx.c,axis=2)
        self.co = cg.c.transpose(1,3,0,2,4)

    def __call__(self,ell,y,gain):
        ell,y,gain = np.broadcast_arrays(ell,y,gain)
        B,Bg = self.boundary(gain),self.boundary(gain,1)
        x = ell-(np.log(B)+np.logaddexp(y,-y)-np.log(2.))
        if (np.any(gain<0) or np.any(gain>.6) or not np.all(np.isfinite(x))
                or np.any(x>self.x[-1]+1.e-13)):
            raise ValueError('Use gain in [0,.6] and finite states in the solved range')
        i = np.clip(np.searchsorted(self.g,gain)-1,0,len(self.g)-2)
        j = np.clip(np.searchsorted(self.x,x)-1,0,len(self.x)-2)
        def powers(t):
            one = np.ones_like(t)
            return (np.stack([t**3,t*t,t,one],axis=-1),
                    np.stack([3*t*t,2*t,one,0*one],axis=-1))
        t,dt = powers(gain-self.g[i])
        v,dv = powers(np.maximum(x,0.)-self.x[j])
        co = self.co[i,j]
        def apply(a,b):
            return np.moveaxis(np.einsum('...i,...ijk,...j->...k',a,co,b),-1,0)
        e,e2 = apply(t,v)
        ex,e2x = apply(t,dv)
        eg,e2g = apply(dt,v)
        return readout(self.c,B,Bg,x,y,e,ex,eg,e2,e2x,e2g)


def pathwise(table,seed=2077,n=128,steps=32,dt=.025):
    """Latent paths continue after contact. This is an encoder gradient check."""
    rng = np.random.default_rng(seed)
    increments = rng.standard_normal((steps,n,2))
    c = table.c
    init = rng.uniform(-.15,.15,(2,n))
    params = np.array([.49,.42,.4])

    def run(params,detach=False):
        ell,y = init+params[:2,None]
        gain = params[2]
        B,Bg = table.boundary(gain),table.boundary(gain,1)
        x = ell-np.log(B*np.cosh(y))
        y0 = y.copy()
        loss = 0.
        tape = []
        for draw in increments:
            ell = x+np.log(B*np.cosh(y))
            o = table(ell,y,gain)
            a,p,b = o['A'],o['P'],o['log_boundary']
            loss += .5*np.sum(a*a+p*p+b*b)
            h = np.sqrt(2*dt*c.v(x))
            dydx = dt*c.eps*(1-np.tanh(x)**2)*draw[:,1]/h
            tape.append((a*o['A_logV']+p*o['P_logV'],
                         a*o['A_y_shape']+b*np.tanh(y),a*o['A_gain_shape']+b*Bg/B,dydx))
            x = x+c.mu*dt+c.sigma*np.sqrt(dt)*draw[:,0]
            y = y+h*draw[:,1]
        dx,dy,dg = 0.,0.,0.
        for lx,ly,lg,dydx in tape[::-1]:
            dx = dx+lx+(0. if detach else dy*dydx)
            dy = dy+ly
            dg = dg+lg
        grad = np.array([np.sum(dx),np.sum(dy-np.tanh(y0)*dx),np.sum(dg-dx*Bg/B)])
        return loss/(steps*n),grad/(steps*n)
    value,g = run(params)
    stopped = run(params,True)[1]
    diff = np.eye(3)*2.e-6
    numerical = np.array([(run(params+d)[0]-run(params-d)[0])/4.e-6 for d in diff])
    return dict(seed=seed,n=n,steps=steps,dt=dt,loss=value,analytical=g.tolist(),
                center_difference=numerical.tolist(),max_error=np.max(abs(g-numerical)),
                detached_variance=stopped.tolist(),detached_max_error=np.max(abs(stopped-numerical)))
