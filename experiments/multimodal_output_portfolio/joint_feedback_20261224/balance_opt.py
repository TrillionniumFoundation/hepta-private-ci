"""Maximize worst relative improvement in four qualities and joint net CE."""
import numpy as np
from scipy.optimize import minimize,linprog
from resource_opt import Problem,C,require

CREDITS=(0.,.5,1.)


class Balance(Problem):
    def __init__(self,q,w,g,ref,mode,lock,s):
        require(mode in ('single','blind','paired') and lock in ('open','fixed')
                and s in CREDITS and g.min()>=0 and g.max()<4,'spec')
        super().__init__(q,w,g//2,g,'feedback',15.,'fixed',1./16.)
        self.s=s
        na=2 if mode=='paired' else 1
        nb=1 if mode=='single' else 4
        self.na,self.nb=na,nb
        self.size=4*(na+nb)
        self.d=self.size+nb
        self.anchor=np.r_[np.tile(ref[:4],na),np.tile(ref[4:],nb),
                          np.full(nb,min(ref[5],ref[7]) if s else 0.)]
        self.lower=np.zeros(self.d)
        self.upper=np.ones(self.d)
        if not s:
            self.upper[self.size:]=0.
        if lock=='fixed':
            self.lower[:4*na]=self.upper[:4*na]=self.anchor[:4*na]
        slots=np.eye(self.d)
        self.rows=[]
        self.resource=[]
        A,B=[],[]
        for j in range(nb):
            i=j//2 if na==2 else 0
            a=slots[4*i:4*i+4]
            b=slots[4*(na+j):4*(na+j+1)]
            h=slots[self.size+j]
            self.rows.append(np.stack([a,b],1))
            cost=C@(a+b)-8*s*h
            self.resource.append(cost)
            A.extend([*(a+b),cost,h-b[1],h-b[3]])
            B.extend([1.]*4+[15.,0.,0.])
        self.A,self.B=map(np.asarray,(A,B))
        self.rows=np.array(self.rows)
        self.resource=np.array(self.resource)
        ids=g if nb>1 else np.zeros_like(g)
        self.map=self.rows[ids]
        self.cost=self.resource[ids]
        self.ref=self.vector(self.anchor)
        self.scale=1.-self.ref
        require(self.scale.min()>1.e-9 and self.feasible(self.anchor),'reference')
        self.bounds=list(zip(self.lower,self.upper))+[(-4.,1.)]*self.n+[(-1.,1.)]
        verts=np.array([[0.,0.,1.],[1.,0.,1.],[0.,1.,1.]])
        require(np.einsum('ki,nmij,kj->nmk',verts,self.q,verts).max()<=4.+1e-10,'range')

    def assess(self,x,y=None):
        v,w,d,q,g,u=super().assess(x,y)
        return v-1/256,w,d,q,g,u-1/256

    def vector(self,x):
        v,_,_,q,_,_=self.assess(x)
        return np.r_[self.w@q,v]

    def gains(self,x):
        return (self.vector(x)-self.ref)/self.scale

    def feasible(self,x):
        return bool((self.A@x<=self.B+1.e-10).all() and
                    (x>=self.lower).all() and (x<=self.upper).all())

    def repair_cone(self,x):
        # Exact minimum overlap and common contraction from the locked lower corner.
        x=x.clip(self.lower,self.upper)
        parts=(self.rows@x)[:,:,1]
        x[self.size:]=np.minimum(parts[:,1],parts[:,3]) if self.s else 0.
        lower=self.lower
        need=self.A@(x-lower)
        balance=self.B-self.A@lower
        hit=need>balance
        if hit.any():
            rate=max(0.,min(1.,np.min(balance[hit]/need[hit]))-1.e-14)
            x=lower+rate*(x-lower)
            b=(self.rows@x)[:,:,1]
            x[self.size:]=np.minimum(b[:,1],b[:,3]) if self.s else 0.
        require(self.feasible(x),'physical')
        return x

    def packed(self,x):
        return np.r_[x,self.quality(x)[0].min(1),self.gains(x).min()]

    def residual(self,z,derivative=False):
        x,y,t=z[:self.d],z[self.d:-1],z[-1]
        v,w,d,q,g,_=self.assess(x,y)
        if not derivative:
            return np.r_[self.B-self.A@x,(q-y[:,None]).ravel(),
                         (np.r_[self.w@q,v]-self.ref)/self.scale-t]
        linear=np.c_[ -self.A,np.zeros((len(self.A),self.n+1))]
        epigraph=np.c_[g.reshape(-1,self.d),-self.slack,np.zeros(4*self.n)]
        grad=np.vstack([np.einsum('i,ijk->jk',self.w,g),d])/self.scale[:,None]
        tail=np.zeros((5,self.n+1))
        tail[:,-1]=-1.
        tail[-1,:-1]=w/(2*self.scale[-1])
        return np.vstack([linear,epigraph,np.c_[grad,tail]])

    def support(self,x):
        z=self.packed(x)
        # Every nonlinear residual is concave. Tangents at z bound the true domain.
        a=-self.residual(z,True)
        b=self.residual(z)+a@z
        c=np.zeros_like(z)
        c[-1]=1.
        lp=linprog(-c,A_ub=a,b_ub=b,bounds=self.bounds,method='highs',
             options=dict(primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9))
        require(lp.success,'linear support')
        p=np.maximum(0.,-lp.ineqlin.marginals)
        r=c-a.T@p
        lo,hi=np.array(self.bounds).T
        value=b@p+np.maximum(lo*r,hi*r).sum()
        require(value>=z[-1]-1.e-9,'dual')
        return max(0.,float(value-z[-1])),lp.x[:self.d]

    def fit(self):
        x=self.anchor.copy()
        gap,_=self.support(x)
        best=(0.,x,gap)
        steps=0
        for k in range(5):
            if best[2]<2.e-8:
                break
            z=self.packed(x)
            grad=np.zeros_like(z)
            grad[-1]=-10.
            r=minimize(lambda v:(grad@v,grad),z,jac=True,method='SLSQP',bounds=self.bounds,
                   constraints=[dict(type='ineq',fun=self.residual,jac=lambda v:self.residual(v,True))],
                   options=dict(maxiter=500,ftol=5.e-14,disp=False))
            steps+=r.nit
            u=self.repair_cone(r.x[:self.d])
            gap,direction=self.support(u)
            v=float(self.gains(u).min())
            if v>best[0]+1.e-10 or (v>=best[0]-1.e-11 and gap<best[2]):
                best=(v,u,gap)
            x=self.repair_cone(u+(.05**(1+k))*(direction-u))
        v,x,gap=best
        require(v>=-1.e-10 and self.feasible(x) and self.residual(self.packed(x)).min()>-1.e-9,
                'training feasibility')
        return x,dict(value=v,gap=gap,steps=int(steps))
