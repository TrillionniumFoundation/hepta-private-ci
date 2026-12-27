"""Prove behavior without requiring full linear rank for every parameter."""
from validate import *


class Surrogate(Lifted):
    def __init__(self,x,rank):
        H=x[:,KEEP]
        n,d=H.shape
        assert 0<rank<=min(n-2,d)
        self.h=dyadic(H)
        self.mass=rounding(x)
        U,s,V=np.linalg.svd(H,full_matrices=True)
        if s[rank-1]<1.e-12:raise ArithmeticError('unstable basis')
        self.P=dyadic(U[:,rank:]@U[:,rank:].T)
        if any(v*10**14<=D for v in np.diag(self.P)):
            raise ArithmeticError('isolated row')
        self.residual=abs(self.P@self.h).sum(axis=1)
        A=dyadic((V[:rank].T/s[:rank])@U[:,:rank].T)
        goal=dyadic(V[:rank].T@V[:rank])*D
        for _ in range(3):
            A=A+((goal-A@self.h)@A+D**2//2)//D**2
        if norm(A.T)>2**38*D:raise ArithmeticError('inverse overflow')
        self.A=np.asarray(A,dtype=float)/float(D)
        self.defect=np.asarray(np.eye(d,dtype=object)*D**2-A@self.h,dtype=float)/float(D)**2


class Compact(Projection):
    def __init__(self,*info):
        super().__init__(*info)
        self.defect=info[0].defect

    def budget(self,X):
        x=X[:,KEEP]
        # Extra contribution x(I-AH)(t-theta) before tanh. The Lipschitz
        # inequality permits adding this amount after linearizing the rest.
        z=abs(x@self.defect)+1.e-13*(1.+abs(x)@abs(self.defect))
        return 4.*z.sum(1)*(1.+1.e-9)

    def image(self,X):
        g=super().image(X)
        return Geometry(g.H,g.S,g.E+self.budget(X)[:,None])


def controls(cfg,seed,m,r):
    raw=[u for u in candidates(seed)if code(u)]
    include=[]
    for p in worlds.DOMAIN['prior_distance']:
        include.extend([i for i,(u,s)in enumerate(raw)if s['tick']==0 and u['prior_distance']==p][:4])
    pool=[raw[i]for i in include]+[e for i,e in enumerate(raw)if i not in include]
    Z=columns(cfg,pool)[0]
    U=np.linalg.svd(Z,full_matrices=False)[0][:,:r]
    chosen=choose(U,m,must=len(include),groups=np.array([code(u)for u in pool]),cap=46)
    return [pool[i]for i in chosen]


def identify(cfg,index,q,bits,r):
    x=columns(cfg,q)[1]
    y,kept,bad=log_front(cfg,q,x,index,bits)
    theta,j=decode_front(x[kept][:,KEEP],y,bits)['ridge']
    if abs(theta).max()>2.:return None,'coefficient over 2'
    try:guard=Surrogate(x[kept],r)
    except ArithmeticError as err:return None,str(err)
    if not guard.intervals(y,theta,j,bits):return None,'gross error unresolved'
    validate_front(cfg,x[kept],y,bits)
    assert np.array_equal(bad,j)
    return restore(cfg,theta),(guard,x[kept],y,theta,j,bits)


def explore():
    cfg=make_parent(0)[0]
    held=worlds.sample(SECOND,96,'new-real-front')
    for m,r in ((76,72),(80,76),(82,78),(84,80),(86,80),(88,80),(88,82)):
        q=controls(cfg,DRAFT,m,r)
        front,info=identify(cfg,0,q,24,r)
        if front is None:print(m,r,info,flush=True);continue
        obs=output(cfg,0,assemble(front,q,DRAFT))
        sensor=Compact(*info)
        model=head(front,obs)
        t=trace(held,model)
        worst=float(max(sensor.budget(t.x)))
        p=proof(sensor,obs,t)
        if p is None:
            print(m,r,'output',worst,flush=True);continue
        audit(t,p,cfg)
        print(m,r,worst,p['sizes'],summary(t,p['points']),flush=True)


if __name__=='__main__':explore()
