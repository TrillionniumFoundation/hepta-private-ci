"""Sparse sequential minimum-norm projection and fixed-support reverse-mode control."""
from inverse import (np,F,RADIUS,MAX,check,CTX,BASE,BASE_WORDS,ExactHead,instance,clock)
from scipy.linalg import solve_triangular
from scipy.optimize import nnls,minimize

U=np.column_stack((BASE.network['w1'],BASE.network['b1']))
D=U.size
W=np.r_[U.ravel(),BASE_WORDS.ravel()]
FEE=31*86+3
HEAD=np.arange(D,W.size)
MASK=np.delete(HEAD,98)
ALL=np.arange(W.size)
NEXT=4.e-5
GAP=2.**-15
STAGES=(1500,800,500,400,350,300,260,230,216,208,204,200,196)
assert U.shape==(48,86) and not U[:,3].any()


def raw(p,s):
    pred=BASE.predict(p,s)
    x=np.r_[CTX.public_features(p,s),pred['mass'],pred['bank'],1.]
    assert x.shape==(86,) and x[3]==s['charges']
    return x


def layers(w):
    return w[:D].reshape(48,86),w[D:].reshape(4,49)


def dual(a,b):
    den=np.linalg.norm(a,axis=1)
    aa=a/den[:,None]
    rhs=b/den
    L=np.linalg.cholesky(aa@aa.T+np.eye(len(rhs))*1.e-10)
    mu=nnls(L.T,solve_triangular(L,rhs,lower=True),maxiter=2048)[0]
    return mu/den


def topk(d,ids,k):
    return np.sort(ids[np.argsort(-np.abs(d[ids]),kind='stable')[:k]])


class Graph:
    def __init__(self,p,t):
        h=ExactHead(p,t)
        self.x=np.stack([raw(p,s) for s in check(p,t)[0].values()])
        self.at=h.ids
        self.X=self.x[h.ids]
        self.diff=h.diff
        self.weight=h.weight
        self.calls=0
        assert np.max(abs(h.H[:,:48]-np.tanh(self.x@U.T)))<1.e-12

    def margins(self,d):
        self.calls+=1
        u,v=layers(W+d)
        h=np.column_stack((np.tanh(self.x@u.T),np.ones(len(self.x))))
        y=h@v.T
        z=y[:,3].copy()
        y[:,3]=np.tanh(.5*z)
        g=(self.diff*y[self.at]).sum(axis=1)
        return g,h,z,y,v

    def gradient(self,d):
        g,h,z,y,v=self.margins(d)
        c=self.diff.copy()
        c[:,3]*=.5*(1-y[self.at,3]**2)
        back=(c@v[:,:48])*(1-h[self.at,:48]**2)
        a=np.column_stack(((back[:,:,None]*self.X[:,None,:]).reshape(len(g),D),
                 (c[:,:,None]*h[self.at,None,:]).reshape(len(g),196)))
        return g,a

    def project(self,d,S,margin=NEXT):
        g,A=self.gradient(d)
        a=A[:,S]
        mu=dual(a,margin-g+a@d[S])
        full=A.T@mu
        new=np.zeros_like(W)
        new[S]=full[S]
        return new,full,A[mu>0]

    def converge(self,d,S,iters=12):
        x=np.zeros_like(W)
        x[S]=d[S]
        for j in range(iters):
            y,full,A=self.project(x,S)
            if np.linalg.norm(y-x)<1.e-8:
                x=y
                break
            x=.7*y+.3*x
        return x

    def exchange(self,d,S):
        _,full,A=self.project(d,S)
        B=A[:,S]
        L=np.linalg.cholesky(B@B.T+np.eye(len(B))*1.e-12)
        lev=(solve_triangular(L,A,lower=True)**2).sum(axis=0)
        x=np.setdiff1d(ALL,S,assume_unique=True)
        add=x[np.argsort(-full[x]**2/(1+lev[x]),kind='stable')[:8]]
        rem=S[np.argsort(d[S]**2/np.maximum(1.-lev[S],1.e-14),kind='stable')[:8]]
        for n in (8,4,2,1):
            T=np.union1d(np.setdiff1d(S,rem[:n]),add[:n])
            z=self.converge(d,T)
            if z@z<d@d-1.e-11 and self.margins(z)[0].min()>GAP:
                return z,T
        return None

    def sparse(self,progress=False):
        d=np.zeros_like(W)
        S=ALL
        path=[]
        for k in (len(W),)+STAGES:
            S=topk(d,S,k)
            d=self.converge(d,S,24 if k==len(W) else 12)
            path.append([k,float(np.linalg.norm(d)),float(self.margins(d)[0].min())])
            if progress:
                print(path[-1],flush=True)
        for j in range(20):
            better=self.exchange(d,S)
            if not better:
                break
            d,S=better
            path.append([196,float(np.linalg.norm(d)),float(self.margins(d)[0].min())])
            if progress:
                print(path[-1],flush=True)
        return d,S,path

    def local(self,fee):
        d=np.zeros_like(W)
        if fee:
            d[FEE]=-.125
        use=MASK if fee else HEAD
        active=use-D
        for k in range(1,13):
            _,h,logit,y,v=self.margins(d)
            z=logit[self.at]
            slope=(np.tanh((z+.025)/2)-np.tanh((z-.025)/2))/.05
            offset=np.tanh(z/2)-z*slope
            c=self.diff.copy()
            c[:,3]*=slope
            a=(c[:,:,None]*h[self.at,None,:]).reshape(len(z),196)
            b=2.**-13-a@BASE_WORDS.ravel()-self.diff[:,3]*offset
            a=a[:,active]
            d[use]=a.T@dual(a,b)
            if self.margins(d)[0].min()>=GAP:
                break
        return d,dict(rounds=k)


    def loss(self,d,rho,margin):
        g,h,z,y,v=self.margins(d)
        r=np.minimum(g-margin,0.)
        a=r*self.weight
        c=a[:,None]*self.diff
        c[:,3]*=.5*(1-y[self.at,3]**2)
        back=(c@v[:,:48])*(1-h[self.at,:48]**2)
        grad=np.r_[(back.T@self.X).ravel(),(c.T@h[self.at]).ravel()]
        return float(.5*(r@a+rho*(d@d))),grad+rho*d

    def train(self,S,fee=False):
        base=np.zeros_like(W)
        if fee:
            assert FEE not in S
            base[FEE]=-.125
        cap=(float(RADIUS)**2-base@base)**.5*(1-2.**-34)
        def put(x):
            d=base.copy()
            d[S]=x
            return d
        calls=0
        checks=0
        saved=None
        best=-np.inf
        def watch(x):
            nonlocal best,saved,checks
            norm=np.linalg.norm(x)
            d=put(x if norm<=cap else x*(cap/norm))
            gap=float(self.margins(d)[0].min())
            best=max(best,gap)
            checks+=1
            if gap>=GAP:
                saved=d
                raise StopIteration
        x=np.zeros(len(S))
        for rho,margin in ((2.**-13,2.**-13),(2.**-20,2.**-13),
                             (2.**-26,2.**-13),(2.**-32,4.e-5)):
            def loss(x):
                nonlocal calls
                if calls>=MAX:
                    raise RuntimeError('budget')
                calls+=1
                val,g=self.loss(put(x),rho,margin)
                return val,g[S]
            try:
                sol=minimize(loss,x,jac=True,method='L-BFGS-B',callback=watch,
                             options=dict(maxiter=MAX,maxfun=MAX,maxls=48,
                                      maxcor=40,ftol=2.**-52,gtol=1.e-13))
            except RuntimeError as exc:
                if str(exc)!='budget':
                    raise
                break
            if saved is not None:
                break
            x=sol.x
        return saved,dict(calls=calls,checks=checks,best=best if checks else None)

    def chord(self,d,ids):
        g,h,z,y,v=self.margins(d)
        a=.05
        u,_=layers(W+d)
        pre=self.x@u.T
        slope=(np.tanh(pre+a)-np.tanh(pre-a))/(2*a)
        c=self.diff.copy()
        c[:,3]*=((np.tanh((z+a)/2)-np.tanh((z-a)/2))/(2*a))[self.at]
        back=(c@v[:,:48])*slope[self.at]
        A=np.column_stack(((back[:,:,None]*self.X[:,None,:]).reshape(len(g),D),
                 (c[:,:,None]*h[self.at,None,:]).reshape(len(g),196)))
        B=A[:,ids]
        mu=dual(B,NEXT-g+B@d[ids])
        return A.T@mu

    def choose(self,d,k):
        score=self.chord(d,HEAD)
        return np.union1d(topk(score,ALL[:D],k),topk(d,HEAD,196-k))

    def fixed(self,d,number=28):
        S=self.choose(d,number)
        x=np.zeros_like(W)
        x[S]=d[S]
        for _ in range(24):
            z=self.chord(x,S)
            x[S]=.7*z[S]+.3*x[S]
            if x@x<.625**2 and self.margins(x)[0].min()>=GAP:
                break
        return x,S
