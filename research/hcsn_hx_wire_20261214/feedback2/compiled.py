"""Compile the switching equilibrium into a two-input, three-output BP operator.

Columns in the Jacobian are log(V) and gain. Output order is Call, Panic and
log(B/B1). The table is for the pre-switch state, not a joint-path simulator.
"""
import numpy as np
from scipy.interpolate import CubicHermiteSpline, CubicSpline
from scipy.special import expit
from equilibrium import Solver


class Channels:
    def __init__(self,solver=None,ng=13,stride=4,limit=3.2):
        solver = Solver(dx=.005,L=12.,nt=160) if solver is None else solver
        self.B1 = solver.c.B1
        self.gains = np.linspace(0.,.6,ng)
        solutions = [solver.solve(g) for g in self.gains]
        self.boundary = CubicHermiteSpline(self.gains,[s['B'] for s in solutions],
                                          [s['Bg'] for s in solutions])
        keep = np.where(solver.x<=limit)[0][::stride]
        self.x = solver.x[keep]
        def grid(names):
            return np.stack([np.stack([s[k][keep] for k in names],axis=-1)
                             for s in solutions])
        values = grid(('A','P'))
        slopes = grid(('Ax','Px'))
        values[:,0] = [0.,1.]
        slopes[:,0] = 0.
        # Hermite in x imposes the zero first derivative at contact on every
        # gain slice. Cubic interpolation in gain preserves these conditions.
        px = CubicHermiteSpline(self.x,values,slopes,axis=1)
        pg = CubicSpline(self.gains,px.c,axis=2)
        self.coeff = pg.c.transpose(1,3,0,2,4)

    def __call__(self,logV,gain):
        logV,gain = np.broadcast_arrays(logV,gain)
        if (not np.isfinite(logV).all() or not np.isfinite(gain).all()
                or (gain<0).any() or (gain>.6).any()):
            raise ValueError('Use finite arguments with gain in [0, 0.6]')
        B,Bg = self.boundary(gain),self.boundary(gain,1)
        x = logV-np.log(B)
        if (x>self.x[-1]+1.e-13).any():
            raise ValueError('Log margin exceeds the table. Recompile a wider grid.')
        j = np.clip(np.searchsorted(self.gains,gain)-1,0,len(self.gains)-2)
        i = np.clip(np.searchsorted(self.x,x)-1,0,len(self.x)-2)
        def powers(u):
            one = np.ones_like(u)
            return (np.stack((u**3,u**2,u,one),axis=-1),
                    np.stack((3*u**2,2*u,one,one*0),axis=-1))
        g,dg = powers(gain-self.gains[j])
        t,dt = powers(np.maximum(x,0)-self.x[i])
        co = self.coeff[j,i]
        def ev(a,b):
            return np.einsum('...i,...ijk,...j->...k',a,co,b)
        y = ev(g,t)
        dy = ev(g,dt)
        dg_fixed = ev(dg,t)-dy*(Bg/B)[...,None]
        active = (x>0)[...,None]
        y = np.where(active,y,[0.,1.])
        dy = np.where(active,dy,0.)
        dg_fixed = np.where(active,dg_fixed,0.)
        y = np.concatenate((y,np.log(B/self.B1)[...,None]),axis=-1)
        jx = np.concatenate((dy,np.zeros_like(B)[...,None]),axis=-1)
        jg = np.concatenate((dg_fixed,(Bg/B)[...,None]),axis=-1)
        return y,np.stack((jx,jg),axis=-1)


def network_check(op):
    """End-to-end scalar VJP through all weights and biases of a four-layer map."""
    rng = np.random.default_rng(1729)
    params = rng.normal(0,.21,size=(4,4,2))
    params[:,3,0] = .49
    params[:,1,0] = .15
    states = rng.normal(0.,.4,size=(64,3))
    target = rng.uniform(0.,1.,size=(64,3))

    def loss(W):
        tape = []
        y = states
        for w in W:
            features = np.c_[y,np.ones(len(y))]
            z = features@w
            a = expit(z[:,1])
            y,J = op(z[:,0],.6*a)
            J[:,:,1] *= (.6*a*(1-a))[:,None]
            tape.append((features,J,w))
        delta = (y-target)/len(y)
        grad = []
        for features,J,w in tape[::-1]:
            dz = np.einsum('bi,bij->bj',delta,J)
            grad.append(features.T@dz)
            delta = dz@w[:3].T
        return np.sum((y-target)**2)/(2*len(y)),np.array(grad[::-1])
    value,grad = loss(params)
    h = 2.e-6
    numerical = np.empty_like(params)
    for index in np.ndindex(params.shape):
        diff = np.zeros_like(params)
        diff[index] = h
        numerical[index] = (loss(params+diff)[0]-loss(params-diff)[0])/(2*h)
    return dict(loss=value,loss_after_gradient_step=loss(params-.01*grad)[0],
                n_parameters=grad.size,n_samples=len(states),gradient_norm=np.linalg.norm(grad),
                max_abs_error=np.max(np.abs(numerical-grad)),
                relative_l2=np.linalg.norm(numerical-grad)/np.linalg.norm(grad))


if __name__=='__main__':
    print(network_check(Channels()))
