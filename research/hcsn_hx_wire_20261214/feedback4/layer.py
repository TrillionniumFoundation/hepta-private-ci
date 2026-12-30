"""Compile the jointly calibrated model into three batched channels and a Jacobian."""
import numpy as np
from scipy.interpolate import CubicHermiteSpline,CubicSpline
from loss import Solver


class Layer:
    """Inputs are log(V), Y, gain. Outputs are Call, true Put, log(V_b)."""
    def __init__(self,solver=None,ng=7,stride=4,xmax=3.2):
        solver = Solver() if solver is None else solver
        self.g = np.linspace(0.,.12,ng)
        rows = [solver.solve(g) for g in self.g]
        self.boundary = CubicHermiteSpline(self.g,[r['B'] for r in rows],[r['Bg'] for r in rows])
        idx = np.where(solver.x<=xmax)[0][::stride]
        self.x = solver.x[idx]
        def grid(keys):
            return np.array([np.stack([p[k][idx] for k in keys],axis=-1) for p in rows])
        values = grid(('E','E2','L','L2'))
        slope = grid(('Ex','E2x','Lx','L2x'))
        slope[:,0] = 0.
        self.loss0 = CubicSpline(self.g,values[:,0,2:])
        hx = CubicHermiteSpline(self.x,values,slope,axis=1)
        self.co = CubicSpline(self.g,hx.c,axis=2).c.transpose(1,3,0,2,4)

    def __call__(self,ell,y,gain):
        ell,y,gain = np.broadcast_arrays(ell,y,gain)
        if not (np.all(np.isfinite(gain)) and np.all((gain>=0.)&(gain<=.12))):
            raise ValueError('Use finite gains in [0,.12]')
        B,Bg = self.boundary(gain),self.boundary(gain,1)
        logB = np.log(B)+np.logaddexp(y,-y)-np.log(2.)
        x = ell-logB
        if not np.all(np.isfinite(x)) or np.any(x>self.x[-1]+1.e-13):
            raise ValueError('Use finite inputs, positive margin no larger than the grid')
        i = np.clip(np.searchsorted(self.g,gain)-1,0,len(self.g)-2)
        j = np.clip(np.searchsorted(self.x,x)-1,0,len(self.x)-2)
        def powers(v):
            one = np.ones_like(v)
            return (np.stack([v**3,v*v,v,one],axis=-1),
                    np.stack([3*v*v,2*v,one,0*one],axis=-1))
        a,da = powers(gain-self.g[i])
        b,db = powers(np.maximum(x,0.)-self.x[j])
        co = self.co[i,j]
        def ev(u,v):
            return np.einsum('...i,...ijk,...j->...k',u,co,v)
        t = np.tanh(y)
        w = np.stack([1+t,1-t],axis=-1)/2
        wy = np.stack([1-t*t,t*t-1],axis=-1)/2
        def pair(v,r=w):
            return np.sum(v*r,axis=-1)
        def mix(z,r=w):
            return pair(z[...,:2],r),pair(z[...,2:],r)
        levels = ev(a,b)
        e,l = mix(levels)
        ex,lx = mix(ev(a,db))
        eg,lg = mix(ev(da,b))
        ey,ly = mix(levels,wy)
        z = self.loss0(gain)
        l0,l0y,l0g = pair(z),pair(z,wy),pair(self.loss0(gain,1))
        live = x>0
        A = np.where(live,e/(B+e),0.)
        P = np.where(live,l/l0,1.)
        Ax = B*ex/(B+e)**2
        Px = lx/l0
        Ay = B*ey/(B+e)**2-t*Ax
        Py = (ly-P*l0y)/l0-t*Px
        Ag = (B*eg-Bg*e)/(B+e)**2-Ax*Bg/B
        Pg = (lg-P*l0g)/l0-Px*Bg/B
        J = np.stack([np.where(live[...,None],np.stack([Ax,Ay,Ag],axis=-1),0.),
                      np.where(live[...,None],np.stack([Px,Py,Pg],axis=-1),0.),
                      np.stack([np.zeros_like(t),t,Bg/B],axis=-1)],axis=-2)
        return np.stack([A,P,logB],axis=-1),J
