"""Convex output floors, optional equality locks and an outer LP bound."""
import numpy as np
from scipy.optimize import minimize,linprog
from resource_opt import Problem,require

FLOORS=('free','mean','person')
LOCKS=('open','fixed','text','other')
TOL=1.e-10


class Guard(Problem):
    def __init__(self,q,w,g,people,ref,tied,lock,floor,fit=True):
        require(lock in LOCKS and floor in FLOORS,'specification')
        super().__init__(q,w,g//2,g,'feedback',15.,'fixed',1./16)
        if tied:  # Same first action even if the second gate has four outcomes.
            t=np.eye(20)[[0,1,2,3,0,1,2,3,*range(4,20)]]
            self.map=self.map@t
            self.A=self.A@t
            self.cost=self.cost@t
            self.d=20
            self.lower=np.zeros(self.d)
            self.upper=np.ones(self.d)
        size=self.d-16
        anchor=np.r_[np.tile(ref[:4],size//4),np.tile(ref[4:],4)]
        self.anchor=anchor
        require(anchor.shape==(self.d,) and np.min(anchor)>=0 and
                (self.A@anchor<=self.B+1.e-12).all(),'anchor')
        self.active=np.ones(self.d,bool)
        if lock!='open':
            self.active[:size]=False
            if lock in ('text','other'):
                self.active[size:]=np.tile(np.arange(4)==0,4)==(lock=='text')
        self.lower[~self.active]=self.upper[~self.active]=anchor[~self.active]
        if fit:  # A mean budget is a training-population constraint only.
            cost=w@self.cost
            self.A=np.vstack([self.A,cost])
            self.B=np.r_[self.B,cost@anchor]
        W=np.empty((0,self.n))
        if floor=='mean':
            W=w[None,:]
        if floor=='person':
            W=np.stack([w*(people==i)/w[people==i].sum() for i in np.unique(people)])
        self.H=np.kron(W,np.eye(4))
        self.target=self.H@self.quality(anchor)[0].reshape(-1)

    def assess(self,x,y=None):
        v,w,d,q,g,u=super().assess(x,y)
        return v-1/256,w,d,q,g,u-1/256

    def slack_min(self,x):
        return float(np.min(np.r_[self.B-self.A@x,x-self.lower,self.upper-x,
                         self.H@self.quality(x)[0].ravel()-self.target]))

    def repair(self,x):
        x=self.project(x)
        if self.slack_min(x)>=-TOL/2:
            return x
        low,high=0.,1.
        for _ in range(52):
            t=(low+high)/2
            if self.slack_min(self.anchor+t*(x-self.anchor))>=-TOL/2:
                low=t
            else:
                high=t
        return self.project(self.anchor+low*(x-self.anchor))

    def support(self,x):
        v,w,d,q,g,_=self.assess(x)
        g=g.reshape(-1,self.d)
        c0=q.ravel()-g@x
        a=np.block([[self.A,np.zeros((len(self.A),self.n))],
                    [-g,self.slack],
                    [-self.H@g,np.zeros((len(self.H),self.n))]])
        b=np.r_[self.B,c0,self.H@c0-self.target]
        c=np.r_[d,w/2]
        constant=d@x+w@q.min(-1)/2
        lower=np.r_[self.lower,np.full(self.n,-4.)]
        upper=np.r_[self.upper,np.ones(self.n)]
        vertices=np.array([[0.,0.,1.],[1.,0.,1.],[0.,1.,1.]])
        require(np.einsum('ki,nmij,kj->nmk',vertices,self.q,vertices).max()<=4.+TOL,'range')
        lp=linprog(-c,A_ub=a,b_ub=b,bounds=list(zip(lower,upper)),method='highs',
                   options=dict(primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9))
        require(lp.success,'support program')
        p=np.maximum(0.,-lp.ineqlin.marginals)
        residual=c-a.T@p
        upper_bound=b@p+np.maximum(lower*residual,upper*residual).sum()-constant
        require(upper_bound>=-TOL,'dual')
        return max(0.,upper_bound),lp.x[:self.d],v

    def fit(self):
        def obj(z):
            v,w,d,*_=self.assess(z[:self.d],z[self.d:])
            return -100*v,-100*np.r_[d,w/2]

        def cons(z):
            x,y=z[:self.d],z[self.d:]
            q=self.quality(x)[0]
            return np.r_[self.B-self.A@x,(q-y[:,None]).ravel(),
                         100*(self.H@q.ravel()-self.target)]

        def jac(z):
            g=self.quality(z[:self.d])[1].reshape(-1,self.d)
            return np.block([[-self.A,np.zeros((len(self.A),self.n))],
                             [g,-self.slack],[100*self.H@g,np.zeros((len(self.H),self.n))]])
        x=self.anchor.copy()
        gap,_,v=self.support(x)
        best=(v,x,gap)
        steps=0
        for k in range(4):
            if best[2]<1e-8:
                break
            start=np.r_[x,self.quality(x)[0].min(-1)]
            res=minimize(obj,start,jac=True,method='SLSQP',
                  bounds=list(zip(self.lower,self.upper))+[(-4,1)]*self.n,
                  constraints=[dict(type='ineq',fun=cons,jac=jac)],
                  options=dict(maxiter=350,ftol=2.e-13,disp=False))
            steps+=res.nit
            x=self.repair(res.x[:self.d])
            gap,direction,v=self.support(x)
            if v>best[0]+1.e-13 or (v>=best[0] and gap<best[2]):
                best=(v,x.copy(),gap)
            x=self.project(x+(.01**(1+k))*(direction-x))
        v,x,gap=best
        slack=self.slack_min(x)
        require(slack>=-TOL and np.array_equal(x[~self.active],self.anchor[~self.active]),'domain')
        return x,dict(value=float(v),gap=float(gap),slack=slack,steps=int(steps),
                      distance=float(np.linalg.norm(x-self.anchor)))
