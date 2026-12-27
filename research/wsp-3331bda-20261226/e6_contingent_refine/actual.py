"""Use actual nonlinear action margins. This is a post hoc development model."""
from prior import np,check,BASE,BASE_WORDS,CTX,MARGIN,MAX,inputs,solve
from bp import projected,edited
from scipy.optimize import minimize


class ExactHead:
    def __init__(self,p,tree):
        states,actions,labels=check(p,tree)
        actions.update({h:4+int(v) for h,v in labels.items()})
        x=[]
        rows=[]
        diff=[]
        for i,(h,s) in enumerate(states.items()):
            hidden=inputs(p,s,BASE.predict(p,s))
            x.append(hidden)
            action=actions[h]
            basis=np.array([[0,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],
                            [0,0,0,-1],[0,0,0,1]],dtype=float)
            for j,legal in enumerate(CTX.legal(p,s)):
                if legal and j!=action:
                    rows.append(i)
                    diff.append(basis[action]-basis[j])
        self.H=np.asarray(x)
        self.ids=np.asarray(rows)
        self.diff=np.asarray(diff)
        self.X=self.H[self.ids]
        self.weight=1/(self.X*self.X).sum(axis=1)

    def logits(self,x):
        return self.H@edited(projected(x)).T

    def margins(self,x):
        y=self.logits(x)
        y[:,3]=2*BASE.sigmoid(y[:,3])-1
        return (self.diff*y[self.ids]).sum(axis=1)

    def loss(self,x,rho):
        y=self.X@(BASE_WORDS+x.reshape(4,49)).T
        y[:,3]=np.tanh(y[:,3]/2.)
        d=np.minimum((y*self.diff).sum(axis=1)-MARGIN,0.)
        weighted=d*self.weight
        loss=.5*(weighted@d+rho*(x@x))
        rows=self.diff*weighted[:,None]
        rows[:,3]*=.5*(1.-y[:,3]**2)
        grad=(rows.T@self.X).ravel()+rho*x
        return float(loss),grad

    def nonlinear(self):
        x=np.zeros(196)
        n=0
        best=-np.inf
        found=None
        def watch(z):
            nonlocal best,found
            v=float(self.margins(z).min())
            best=max(best,v)
            if v>=MARGIN/8:
                found=z.copy()
                raise StopIteration
        for rho in (2**-16,2**-24,2**-32):
            def obj(z):
                nonlocal n
                if n>=MAX:
                    raise RuntimeError('nonlinear gradient budget')
                n+=1
                return self.loss(z,rho)
            try:
                sol=minimize(obj,x,jac=True,method='L-BFGS-B',callback=watch,
                      options=dict(maxiter=MAX,maxfun=MAX,maxls=48,maxcor=32,ftol=2**-52,gtol=1e-12))
            except RuntimeError as exc:
                if str(exc)!='nonlinear gradient budget':
                    raise
                break
            if found is not None:
                return projected(found),dict(calls=n,best=best)
            x=sol.x
        return None,dict(calls=n,best=best,reason='nonlinear gradient no hit')

    def secant(self):
        x=np.zeros(196)
        best=-np.inf
        raw=[]
        for n in range(1,25):
            z=self.logits(x)[self.ids,3]
            k=np.divide(np.tanh(.5*z),z,where=z!=0.,out=np.full_like(z,.5))
            coeff=self.diff.copy()
            coeff[:,3]*=k
            A=(coeff[:,:,None]*self.X[:,None,:]).reshape(len(z),196)
            b=MARGIN-A@BASE_WORDS.ravel()
            sigma=np.sqrt(self.weight)
            try:
                x,report=solve(A*sigma[:,None],b*sigma,'direct')
            except (RuntimeError,np.linalg.LinAlgError):
                break
            raw.append(report['norm'])
            v=float(self.margins(x).min())
            best=max(best,v)
            if v>=MARGIN/8:
                return projected(x),dict(rounds=n,best=best,last_norm=raw[-1])
        return None,dict(rounds=n,best=best,reason='secant no hit',norms=raw)
