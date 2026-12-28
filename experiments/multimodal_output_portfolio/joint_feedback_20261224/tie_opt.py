"""Resolve a common binding text optimum under four secondary objectives."""
import numpy as np
from scipy.optimize import minimize,linprog
from resource_opt import require,aggregate
from text_limit import solve

RULES=('rest','net','near','delete')
RELAX=1.e-7


class Ties:
    def __init__(self,t,p,primary,rule):
        self.t=t
        self.rule=rule
        ids,chosen,r=solve(t)
        self.info=r
        self.goal=r['value']-RELAX
        require(rule in RULES and r['gap']<1.e-9 and
                abs(r['value']-t.gains(primary).min())<RELAX,'active')
        t.lower[ids]=t.upper[ids]=chosen
        t.bounds=list(zip(t.lower,t.upper))+[(-4.,1.)]*t.n+[(-1000.,1.)]
        self.seed=t.repair_cone(primary)
        self.weights=[t.w]
        if rule=='delete':
            for j in np.unique(p):
                h=t.w*(p!=j)
                self.weights.append(h/h.sum())
        _,_,_,q,_,u=t.assess(t.anchor)
        self.base=np.stack([np.r_[w@q[:,1:],aggregate(u,w,1.)[0]] for w in self.weights])
        require((self.base<1.-1e-9).all(),'denominators')
        self.scale=1.-self.base

    def rates(self,x,y=None,grad=False):
        t=self.t
        _,_,_,q,g,u=t.assess(x,y)
        values=[]
        jac=[]
        for w in self.weights:
            ce,nu=aggregate(u,w,1.)
            values.append(np.r_[w@q[:,1:],ce])
            if grad:
                d=nu@(g.sum(1)/8-t.price*t.cost/256)
                h=np.vstack([np.einsum('n,nij->ij',w,g[:,1:]),d])
                j=np.zeros((4,t.n))
                j[3]=nu/2
                jac.append(np.c_[h,j])
        rates=(np.array(values)-self.base)/self.scale
        if grad:
            return rates,np.stack(jac)/self.scale[:,:,None],q,g
        return rates

    def obj(self,x,r):
        if self.rule in ('rest','delete'):
            return float(r.min())
        if self.rule=='net':
            return float(r[0,-1])
        return -float(np.square(x-self.t.anchor).sum())

    def pack(self,x):
        return np.r_[x,self.t.quality(x)[0].min(1),self.obj(x,self.rates(x))]

    def constraints(self,z,grad=False):
        t=self.t
        x,y,v=z[:t.d],z[t.d:-1],z[-1]
        r,j,q,g=self.rates(x,y,True)
        if self.rule=='near':
            target=np.array([self.obj(x,r)])
            deriv=np.r_[-2.*(x-t.anchor),np.zeros(t.n)][None,:]
        elif self.rule=='net':
            target=r[0,3:]
            deriv=j[0,3:]
        else:
            target=r.ravel()
            deriv=j.reshape(-1,t.d+t.n)
        if not grad:
            return np.r_[t.B-t.A@x,(q-y[:,None]).ravel(),r[0]-self.goal,target-v]
        return np.vstack([np.c_[-t.A,np.zeros((len(t.A),t.n+1))],
                          np.c_[g.reshape(-1,t.d),-t.slack,np.zeros(4*t.n)],
                          np.c_[j[0],np.zeros(4)],
                          np.c_[deriv,-np.ones(len(deriv))]])

    def gap(self,x):
        t=self.t
        z=self.pack(x)
        a=-self.constraints(z,True)
        b=self.constraints(z)+a@z
        c=np.zeros_like(z)
        c[-1]=1.
        lp=linprog(-c,A_ub=a,b_ub=b,bounds=t.bounds,method='highs',
                  options=dict(primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9))
        require(lp.success,'secondary support')
        p=np.maximum(0.,-lp.ineqlin.marginals)
        r=c-a.T@p
        lo,hi=np.array(t.bounds).T
        upper=b@p+np.maximum(lo*r,hi*r).sum()
        require(upper>=z[-1]-1.e-8,'secondary upper')
        return max(0.,float(upper-z[-1])),lp.x[:t.d]

    def fit(self):
        t=self.t
        x=self.seed
        best=None
        steps=0
        for k in range(4):
            start=self.pack(x)
            grad=np.zeros_like(start)
            grad[-1]=-10.
            sol=minimize(lambda v:(grad@v,grad),start,jac=True,method='SLSQP',bounds=t.bounds,
                          constraints=[dict(type='ineq',fun=self.constraints,
                                        jac=lambda z:self.constraints(z,True))],
                          options=dict(maxiter=600,ftol=1.e-12,disp=False))
            steps+=sol.nit
            y=t.repair_cone(sol.x[:t.d])
            value=self.pack(y)[-1]
            low=self.rates(y)[0].min()
            if low<self.goal-1.e-9:
                x=(self.seed+y)/2
                continue
            gap,direction=self.gap(y)
            if best is None or gap<best['gap']:
                best=dict(value=float(value),gap=gap,floor=float(self.goal),
                     slack=float(low-self.goal),primary=float(t.gains(y).min()))
                chosen=y
            if gap<1.e-7:
                break
            x=t.repair_cone(y+.01**(1+k)*(direction-y))
        require(best is not None,'secondary feasibility')
        return chosen,dict(**best,steps=int(steps))
