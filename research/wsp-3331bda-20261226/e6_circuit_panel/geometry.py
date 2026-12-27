"""Lift a compact E6 input into shared hidden-noise directions."""
from lab import *


class Geometry(NamedTuple):
    H:np.ndarray # rows by 49
    S:np.ndarray # rows by 48 by measurement count
    E:np.ndarray # additive independent remainder

    def take(self,indices):return Geometry(self.H[indices],self.S[indices],self.E[indices])

    def independent(self):
        return Geometry(self.H,self.S[:,:,:0],self.E+abs(self.S).sum(2)*(1.+1.e-9))

    def radius(self):return (self.E+abs(self.S).sum(2))*(1.+1.e-9)


class Projection:
    def __init__(self,guard,X,y,theta,j,bits):
        # Input guard already excluded every competing gross error choice.
        assert np.array_equal(guard.h,dyadic(X[:,KEEP]))
        self.A=guard.A
        self.P=np.asarray(guard.P,dtype=float)/float(D)
        self.rad=np.asarray(guard.residual,dtype=float)/(float(D)**2)
        self.v=np.asarray(dyadic(y)*D-guard.h@dyadic(theta.T),dtype=float)/(float(D)**2)
        self.R=np.asarray(guard.mass,dtype=float)/float(D)+1.5*2.**-bits+LOCAL
        assert np.max(abs(theta))<=2. and np.min(np.diag(self.P))>1.e-14
        self.j=j
        self.theta=theta

    def image(self,X):
        n=len(X)
        m=len(self.A.T)
        assert n<=72 and np.max(abs(X))<=1
        x=X[:,KEEP]
        d=x@self.A
        db=4.e-14*(abs(x)@abs(self.A))+1.e-14
        z=x@self.theta.T
        err=np.zeros_like(z)
        S=np.zeros((n,48,m))
        mass=np.asarray(rounding(X),dtype=float)/float(D)
        for k in np.unique(self.j):
            units=np.flatnonzero(self.j==k)
            p=self.P[k]
            q=p/p[k]
            a=d[:,k,None]*q[None,:]
            w=d-a
            eps=db+db[:,k,None]*abs(q)[None,:]+1.e-12*(1+abs(d)+abs(a))
            w[:,k]=eps[:,k]=0.
            V=self.v[:,units]
            z[:,units]+=w@V
            tol=eps@(abs(V)+self.R[:,None])
            tol+=1.e-12*(abs(w)@abs(V))
            tol+=4.01*(abs(d[:,k,None])+db[:,k,None])*self.rad[k]/p[k]
            err[:,units]=tol
            S[:,units,:]=(w*self.R[None,:])[:,None,:]
        err=(err+mass[:,None])*(1.+1.e-8)+EXEC
        h=np.tanh(z)
        width=err+abs(S).sum(2)*(1.+1.e-9)
        S*=(1.-h**2)[:,:,None]
        remainder=(err+width**2)*(1.+1.e-9)+1.e-12
        assert np.isfinite(S).all()and np.isfinite(remainder).all()
        return Geometry(lift(h),S,remainder)


def output_frames(sensor,obs):
    return [sensor.image(lift(rows))for rows in obs.x]


def uncertainty(lam,source,target=None):
    # The terms in the large summation are not independent. Collapse equal
    # noise sources before taking absolute values. Always return an outer bound.
    n=len(lam)
    M=source.S.shape[2]
    if M:
        v=(lam@source.S.reshape(len(source.H),48*M)).reshape(n,48,M)
        if target is not None:v-=target.S
        residual=abs(v).sum(2)
    else:residual=np.zeros((n,48))
    loss=abs(lam)@source.E
    if target is not None:loss+=target.E
    bound=abs(lam)@source.radius()
    if target is not None:bound+=target.radius()
    return (residual+loss)*(1.+1.e-9)+1.e-12*(1.+bound)


def verify_projection(sensor,ref,X):
    # Evaluation only, including the actual machine tanh on each row.
    g=sensor.image(X)
    actual=design(ref['network'],[X[:,:85]])[0]
    err=abs(actual[:,:48]-g.H[:,:48])
    floor=g.radius()-err
    assert np.min(floor)>=0
    return float(np.max(err)),float(np.min(floor)),float(np.max(g.radius()))
