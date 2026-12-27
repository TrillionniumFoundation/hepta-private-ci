"""An n² terminal-query algorithm (+n−1 optional null references) with a local contraction bound."""
from .probe import (np, Cell, Oracle, ACT, DT, EPS, MIN_EDGE, HERE, Path, save,
                    chain, cyclic, Uncertain)
from dataclasses import dataclass

BOUND=.50


def cancelled():
    # All nodes have paths to the output. The unmodulated depth-2 gains vanish.
    w=np.zeros((5,5))
    w[0,1:3]=[.38,-.38]
    w[1:3,3:]=[[.37,-.31],[.37,-.31]]
    w[3:,:3]=[[.15,.19,-.29],[-.23,.12,.26]]
    w[3,3]=.18
    return w


def gates(blocks,scale_factor):
    """Use deterministic polynomial masks to avoid signed path cancellation."""
    y=np.ones(1)
    bias=[np.zeros(1)]
    for k,A in enumerate(blocks):
        v=y@A
        if np.min(abs(v))<1.e-15:
            raise Uncertain
        if k+1<len(blocks):
            m,n=blocks[k+1].shape
            t=np.linspace(0.,1.,m*n+2)[:,None]
            grid=1+scale_factor*t**np.arange(1,m+1)
            score=np.min(abs((grid*v)@blocks[k+1]),axis=1)
            scale=grid[np.argmax(score)]
            y=scale*v
            bias.append(np.log(scale))
    return bias,v


@dataclass
class Layer:
    groups:list
    blocks:list
    bias:list
    matrices:list
    slopes:np.ndarray
    inverse:np.ndarray
    radius:float
    q:float
    amplitude:float

    def response(self,x):
        # x shape [n stimuli, m unknowns]. Each of m probes has its own first mask.
        z=x[None,:,:]
        for a in self.matrices[::-1]:
            z=np.expm1(z)@a.swapaxes(-1,-2)
        return z[:,:,0].T

    def solve(self,y):
        f=np.expm1(self.amplitude)
        x=np.zeros_like(y)
        for _ in range(150):
            z=x+(y-self.response(x))@self.inverse.T
            z=np.clip(z,-self.radius,self.radius)
            err=np.max(abs(z-x))
            x=z
            if err<1.e-13*f:
                break
        else:
            raise ArithmeticError('contraction iteration failed')
        return (x/f).T

    def controls(self,w,cell,reference):
        # Simulate a virtual network in which all yet unknown rows are zero.
        # At the moving front, arrange the known baseline by local additive controls.
        n=len(w)
        d=len(self.blocks)
        m=len(self.groups[d])
        u=np.zeros((m,n+int(reference),d+2,n))
        u[:,:n,0,:]=self.amplitude*np.eye(n)
        s=u[:,:,0,:].copy()
        h=np.zeros_like(s)
        for t in range(1,d+2):
            r=d+1-t
            if not (np.max(abs(s))<12 and np.isfinite(h).all()):
                raise Uncertain('virtual network outside the numerical range')
            f,p=cell.local(s)
            s,h=f+DT*h+np.expm1(s)@w.T,h+DT*EPS*(p-h)
            ids=self.groups[r]
            ss=self.bias[r][:,None,:] if r==d else self.bias[r]
            u[:,:,t,:][:,:,ids]=ss-s[:,:,ids]
            s[:,:,ids]=ss
        return u.reshape(-1,d+2,n)

    def decode(self,z,reference):
        if np.min(z)<=-1:
            raise Uncertain
        y=np.log1p(z).reshape(len(self.slopes),-1)
        return (y[:,:-1]-y[:,-1:]).T if reference else y.T


def upper(matrices,radius,inverse):
    m=len(inverse)
    e=np.full(m,radius)
    j=np.eye(m)
    z=np.zeros((m,m))
    for a in matrices[::-1]:
        if np.max(e)>20:
            return np.inf
        eta=np.expm1(e)[...,None]
        z=abs(a)@((1.+eta)*z+eta*abs(j))
        j=a@j
        e=(abs(a)@eta)[...,0]
    np.testing.assert_allclose(inverse@j[:,0,:],np.eye(m),atol=1.e-10)
    return float(np.max((abs(inverse)@z[:,0,:]).sum(axis=-1)))


def plan(w,groups,bound,scale_factor=1.):
    blocks=[w[np.ix_(a,b)] for a,b in zip(groups,groups[1:])]
    bias,slopes=gates(blocks,scale_factor)
    m=len(slopes)
    bias.append(np.log1p(2*scale_factor)*np.eye(m))
    matrices=[a*np.exp(b)[...,None,:] for a,b in zip(blocks,bias[1:])]
    inverse=np.linalg.inv(np.exp(bias[-1])*slopes)
    radius=bound*np.expm1(ACT*scale_factor)
    for _ in range(50):
        q=upper(matrices,radius,inverse)
        if q<.60:
            return Layer(groups,blocks,bias,matrices,slopes,inverse,radius,q,np.log1p(radius/bound))
        radius*=.5
    raise Uncertain


def search(n,sense,cell,minimum=MIN_EDGE,bound=BOUND,reference=True,scale_factor=1.):
    assert 0<scale_factor<=1 and bound>0
    amp=ACT*scale_factor
    groups=[np.array([0])]
    w=np.zeros((n,n))
    seen=np.zeros(n,dtype=bool)
    probes=0
    stats=[]
    while True:
        d=len(groups)-1
        j=groups[-1]
        if d==0:
            u=np.zeros((n,2,n))
            u[:,0,:]=amp*np.eye(n)
            probes+=n
            y=sense(u)[0]
            if np.min(y)<=-1:
                raise Uncertain
            a=((np.log1p(y)-cell.local(np.asarray(amp))[0]*np.eye(n)[0])/np.expm1(amp))[None]
        else:
            layer=plan(w,groups,bound,scale_factor)
            u=layer.controls(w,cell,reference)
            probes+=len(u)
            y=layer.decode(sense(u)[0],reference)
            a=layer.solve(y)
            residual=np.max(abs(layer.response(a.T*np.expm1(layer.amplitude))-y))
            stats.append((layer.amplitude,layer.q,np.min(abs(layer.slopes)),residual))
        # Ideal identifiability uses an exact zero test on the unique inverse.
        # This numerical heuristic additionally assumes a known positive gap.
        # Small nonzero edges may be discarded even without measurement noise.
        w[j]=np.where(abs(a)<.5*minimum,0.,a)
        seen[j]=True
        new=np.flatnonzero((w[j]!=0).any(axis=0)&~seen)
        if not len(new):
            break
        groups.append(new)
    return w,seen,probes,np.array(stats),len(groups)-1


def run():
    cell=Cell()
    rows=[]
    for name,w in [('cancel5',cancelled()),('cycle8',cyclic()),('chain7',chain(7)),
                   ('chain12',chain(12))]:
        n=len(w)
        for ref in (False,True):
            for eps in ((0.,1.e-8,1.e-6,1.e-4) if ref else (0.,1.e-6)):
                its=1 if eps==0 else 16
                good=0
                queries=[];errors=[]
                for seed in range(13,13+its):
                    oracle=Oracle(w,cell)
                    try:
                        estimate,seen,probes,stats,depth=search(n,oracle.noisy(eps,seed),cell,reference=ref)
                    except Uncertain:
                        if eps==0:
                            raise
                        continue
                    ok=seen.all() and np.array_equal(np.sign(estimate),np.sign(w))
                    good+=int(ok)
                    queries.append(probes)
                    errors.append(float(np.max(abs(estimate-w))))
                    assert probes<=n*n+int(ref)*(n-1)
                    if eps==0:
                        assert probes==n*n+int(ref)*(n-1)
                        if ref or name!='chain12':
                            assert ok and errors[0]<1.e-7
                        amp,q,gain,res=stats[:,0].min(),stats[:,1].max(),stats[:,2].min(),stats[:,3].max()
                        d=depth
                rows.append(dict(graph=name,n=n,depth_clean=d,reference=int(ref),noise=eps,trials=its,
                                 returned=len(errors),exact_signed_graph=good,tests_max=max(queries,default=""),
                                 max_error=max(errors,default=""),amp_min_clean=amp,q_max_clean=q,
                                 gain_min_clean=gain,residual_clean=res))
    return rows


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    out=p.parse_args().out
    out.mkdir(parents=True,exist_ok=True)
    rows=run()
    save(out/'quadratic.csv',rows)
    print('quadratic cases',len(rows))
