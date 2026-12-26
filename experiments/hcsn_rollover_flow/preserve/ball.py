"""Exact score-change certificates on a feature ball and convex readout edits."""
from update.editor import np,R,solve,initial,trust
from scipy.linalg import eigh,qr
from scipy.optimize import minimize
from fractions import Fraction
from itertools import combinations


PAIRS=tuple(combinations(range(4),2))
CONTRAST=np.stack([np.eye(4)[i]-np.eye(4)[j] for i,j in PAIRS],axis=1)
RADII=(.01,.03,.1,.3)
METHODS=('frozen','joint','rms','copy_shared','copy_joint','fixed','scale','frobenius',
         *(f'pair_{e:g}' for e in RADII))


def dyadic(x):
    """Exact binary64 representation as integers / 2**p."""
    xs=np.asarray(x,dtype='d')
    pairs=[float(q).as_integer_ratio() for q in xs.flat]
    p=max(b.bit_length()-1 for _,b in pairs)
    v=np.fromiter((a<<(p-b.bit_length()+1) for a,b in pairs),dtype=object,count=xs.size)
    return v.reshape(xs.shape),p


def rank_check(w):
    v=qr((w[:,:3]-w[:,3:]).T,pivoting=True)[2][:3]
    z,_=dyadic(w[v,:])
    (a,b,c),(d,e,f),(g,h,i)=z[:,:3]-z[:,3:]
    assert a*(e*i-f*h)+b*(f*g-d*i)+c*(d*h-e*g)!=0


def ball_check(x):
    # ceil gives an upper bound. Scaling a binary64 value by 2**26 is exact here.
    assert x.shape[1]==64 and np.max(abs(x))<=2
    z=np.ceil(np.abs(x)*(1<<26)).astype(np.int64)
    return np.sum(z*z,axis=1)<=4*(1<<52)


def gap_scores(x,w):
    """Exact pre-edit decisions and first-to-second margin for the actual features."""
    assert ball_check(x).all()
    a,k=dyadic(x)
    b,l=dyadic(w)
    product=a@b
    assert np.array_equal(product.argmax(1),(x@w).argmax(1))
    z=np.sort(product,axis=1)
    return z[:,-1]-z[:,-2],k+l


def certify(w,old,eps=None,frobenius=False):
    # Certify the deployed binary64 coefficients. Return an exact squared
    # upper bound on all pair-score changes on the radius-two ball.
    z,k=dyadic(np.stack((w,old)))
    d=z[0]-z[1]
    max2=max(sum(u*u for u in d[:,i]-d[:,j]) for i,j in PAIRS)
    bound2=Fraction(4*max2,1<<(2*k))
    if eps is not None:
        if frobenius:
            assert Fraction(4*sum(u*u for u in d.flat),1<<(2*k))<=Fraction(str(eps))**2
        else:
            assert bound2<=Fraction(str(eps))**2
    return bound2


def guarantee(gaps,power,bound2):
    return (gaps*gaps*bound2.denominator)>(bound2.numerator<<(2*power))


def pair_fit(a,h,w0,eps):
    """Six dual multipliers. The analytic gradient is over the six multipliers only."""
    r=eps/2
    lam,q=eigh(a)
    b=q.T@h
    assert min(lam)>0.
    def solution(t):
        mu,v=eigh((CONTRAST*t)@CONTRAST.T)
        out=((b@v)/(lam[:,None]*r+np.maximum(mu,0)))@v.T
        return out
    def fun(t):
        u=solution(t)
        return np.sum(u*b)+sum(t),1.-np.sum((u@CONTRAST)**2,axis=0)
    result=minimize(fun,np.full(6,np.linalg.norm(h)/6),jac=True,bounds=[(0,None)]*6,
                    method='L-BFGS-B',options=dict(ftol=5.e-15,gtol=1.e-11,maxiter=300,maxls=60))
    t=result.x
    v=solution(t)
    u=q@v
    worst=np.linalg.norm(u@CONTRAST,axis=0).max()
    u*=min(1.,(1.-1.e-10)/max(worst,1.e-24))
    w=w0+r*u
    # Primal objective minus dual lower bound in the original unscaled units.
    z=w-w0
    gap=np.sum(z*(a@z-2*h))+r*fun(t)[0]
    assert min(t)>=0 and -1.e-8<gap<1.e-6
    return w,gap,result.nfev


class Profile:
    """Hold initial statistics and two single-modality groups, no raw examples."""
    def __init__(self,x,y,pen,gain):
        self.old=initial(x,y,pen)
        rank_check(self.old)
        self.s=x.T@x
        self.t=x.T@y
        self.n=len(x)
        self.pen=pen
        self.tau=pen/gain
        self.q=np.zeros((2,R,R))
        self.p=np.zeros((2,R,y.shape[1]))

    def add(self,m,x,y):
        self.q[m]+=x.T@x
        self.p[m]+=x.T@y
        self.n+=len(x)

    def eliminate(self):
        a=self.s+self.pen*np.eye(2*R)
        b=self.t.copy()
        factors=[]
        for j in range(2):
            cols=slice(j*R,(j+1)*R)
            f=solve(self.q[j]+self.tau*np.eye(R),np.c_[self.q[j],self.p[j]])
            factors.append(f)
            a[cols,cols]+=self.tau*f[:,:R]
            b[cols]+=self.tau*f[:,R:]
        return .5*(a+a.T),b,factors

    def recover(self,w,factors):
        return np.vstack([f[:,R:]-f[:,:R]@w[i*R:(i+1)*R] for i,f in enumerate(factors)])

    def cost_increase(self,w,mono,optimal,a,factors):
        extra=mono-w-self.recover(w,factors)
        cost=np.sum((w-optimal)*(a@(w-optimal)))
        for j in range(2):
            e=extra[j*R:(j+1)*R]
            cost+=np.sum(e*((self.q[j]+self.tau*np.eye(R))@e))
        return cost/self.n
