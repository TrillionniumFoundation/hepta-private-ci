"""Nonanticipating two-date intensity allocation with a computable support bound."""
import math
import numpy as np
from scipy.optimize import minimize,linprog,minimize_scalar

C=np.array([4.,8.,8.,16.])
RISKS={'neutral':(0.,0.,0.),'fixed':(1.,1.,1.),'rising':(1.,1.25,1.5)}


def require(ok,label):
    if not ok:
        raise ValueError(label)


def aggregate(u,weights,risk):
    if risk==0.:
        return weights@u,weights.copy()
    a=u.min()
    v=weights*np.exp(-risk*(u-a))
    s=v.sum()
    return a-math.log(s)/risk,v/s


def recursive(u,w,first,last,risks):
    require(np.all(w>0) and abs(w.sum()-1.)<1e-10,'weights')
    if len(set(risks))==1:
        return aggregate(u,w,risks[0])
    prior=w
    values=u.copy()
    marginal=np.ones(len(w))
    # Each intermediate value is repeated for its children. Local derivatives
    # are taken over distinct branches, so remove the repeated conditional mass.
    bins=np.unique(last)
    mass=np.array([prior[last==j].sum() for j in bins])
    v=np.empty(len(bins))
    roots=np.empty(len(bins),int)
    for i,j in enumerate(bins):
        event=last==j
        require(len(np.unique(first[event]))==1,'filtration')
        roots[i]=first[event][0]
        v[i],marginal[event]=aggregate(values[event],prior[event]/mass[i],risks[2])
    ids=np.unique(roots)
    prob=np.array([mass[roots==j].sum() for j in ids])
    early=np.empty(len(ids))
    for i,j in enumerate(ids):
        slot=roots==j
        early[i],d=aggregate(v[slot],mass[slot]/prob[i],risks[1])
        for k,b in zip(bins[slot],d,strict=True):
            marginal[last==k]*=b
    result,d=aggregate(early,prob,risks[0])
    for k,b in zip(ids,d,strict=True):
        marginal[first==k]*=b
    require(abs(marginal.sum()-1)<1e-10 and marginal.min()>0.,'marginal')
    return result,marginal


def quadratic(prior,left,right,target,istext=False):
    # Preserve the full vector geometry with just nine inner products per output.
    n=len(target)
    d=np.stack([(x-prior).reshape(n,-1) for x in (left,right)],1)
    e=(prior-target).reshape(n,1,-1)
    b=np.concatenate([d,e],1)
    return b@b.transpose(0,2,1)/(2. if istext else b.shape[-1])


class Problem:
    def __init__(self,gram,weights,first,last,mode,cap,risk,price=1.):
        self.q=np.asarray(gram,dtype=float)
        self.n=n=len(gram)
        self.w=np.asarray(weights,float)
        self.first,self.last=map(np.asarray,(first,last))
        self.risks=RISKS[risk]
        self.cap=cap
        require(0<=price<=1.,"price")
        self.price=price
        require(self.q.shape==(n,4,3,3) and np.isfinite(self.q).all() and
                np.max(abs(self.q-self.q.swapaxes(-1,-2)))<1e-12 and
                np.linalg.eigvalsh(self.q).min()>-1e-11,'gram')
        if mode=='single':
            a=np.zeros(n,int)
            b=np.zeros(n,int)
            na,nb=1,1
        elif mode=='preset':
            a,b=self.first,self.first
            na,nb=2,2
        elif mode=='feedback':
            a,b=self.first,self.last
            na,nb=2,4
        else:
            raise ValueError(mode)
        self.d=d=4*(na+nb)
        self.lower=np.zeros(d)
        self.upper=np.ones(d)
        # a and b bind to their actual histories, not an event-specific free vector.
        self.map=np.stack([np.eye(d)[4*i[:,None]+np.arange(4)] for i in (a,na+b)],2)
        self.cost=C@self.map.sum(2)
        A=[]
        B=[]
        for j in range(nb):
            u=j if mode!='feedback' else j//2
            combined=np.eye(d)[4*u:4*u+4]+np.eye(d)[4*(na+j):4*(na+j+1)]
            A.extend([*combined,C@combined])
            B.extend([1.]*4+[cap])
        self.A,self.B=map(np.asarray,(A,B))
        self.slack=np.repeat(np.eye(n),4,axis=0)

    def project(self,x):
        require(np.isfinite(x).all(),'finite')
        x=x.clip(self.lower,self.upper)
        slack=self.B-self.A@self.lower
        require(slack.min()>=-1e-12,'infeasible lower corner')
        if not self.lower.any():
            s=max(1.,(self.A@x/self.B).max())
            return x/(s*(1.+2e-15))
        # For locked weights, contract only the free increments, never the
        # fixed part. Adjust violations one row at a time using nonnegative A.
        for row,b in zip(self.A,self.B,strict=True):
            if row@x>b:
                free=(x-self.lower)*(row>0)
                if row@free>0.:
                    x-=free*min(1.,max(0.,(row@x-b+1.e-15)/(row@free)))
        return x.clip(self.lower,self.upper)

    def quality(self,x):
        a=self.map@x
        z=np.concatenate([a,np.ones((*a.shape[:2],1))],2)
        u=np.einsum('...ij,...j->...i',self.q,z)
        q=1.-(z*u).sum(-1)
        grad=-2*np.einsum('...i,...ij->...j',u[:,:,:2],self.map)
        return q,grad

    def aggregate(self,net):
        return recursive(net,self.w,self.first,self.last,self.risks)

    def assess(self,x,y=None):
        q,g=self.quality(x)
        if y is None:
            y=q.min(-1)
        net=q.sum(-1)/8+y/2-self.price*(self.cost@x)/256.
        v,w=self.aggregate(net)
        direct=w@(g.sum(1)/8-self.price*self.cost/256.)
        return v,w,direct,q,g,net

    def support(self,x):
        v,w,d,q,g,_=self.assess(x)
        # Linearization above every q, retaining the nonsmooth minimum via t_i.
        a=np.block([[self.A,np.zeros((len(self.A),self.n))],
                    [-g.reshape(-1,self.d),self.slack]])
        b=np.r_[self.B,(q-g@x).flatten()]
        c=np.r_[d,w/2]
        constant=d@x+w@q.min(-1)/2
        lower=np.r_[self.lower,np.full(self.n,-4.)]
        upper=np.r_[self.upper,np.ones(self.n)]
        vertices=np.array([[0.,0.,1.],[1.,0.,1.],[0.,1.,1.]])
        limit=np.einsum('ki,nmij,kj->nmk',vertices,self.q,vertices)
        require(limit.max()<=4.+1e-10,'range')
        lp=linprog(-c,A_ub=a,b_ub=b,bounds=list(zip(lower,upper)),method='highs',
                   options=dict(primal_feasibility_tolerance=1e-9,dual_feasibility_tolerance=1e-9))
        require(lp.success,'support program')
        # Weak duality remains useful with an approximate LP solution.
        p=np.maximum(0.,-lp.ineqlin.marginals)
        residual=c-a.T@p
        bound=b@p+np.maximum(lower*residual,upper*residual).sum()-constant
        require(bound>=-1e-10,'dual')
        return max(0.,bound),self.project(lp.x[:self.d]),v

    def fit(self):
        x=self.project(np.full(self.d,min(.22,self.cap/80)))
        best=(-math.inf,None,math.inf)
        steps=0
        def obj(z):
            v,w,d,*_=self.assess(z[:self.d],z[self.d:])
            return -100*v,-100*np.r_[d,w/2]
        def constraints(z):
            x,y=z[:self.d],z[self.d:]
            return np.r_[self.B-self.A@x,(self.quality(x)[0]-y[:,None]).flatten()]
        def jac(z):
            g=self.quality(z[:self.d])[1]
            return np.block([[-self.A,np.zeros((len(self.A),self.n))],
                             [g.reshape(-1,self.d),-self.slack]])
        for attempt in range(4):
            start=np.r_[x,self.quality(x)[0].min(-1)]
            res=minimize(obj,start,jac=True,method='SLSQP',bounds=list(zip(self.lower,self.upper))+[(-4,1)]*self.n,
                     constraints=[dict(type='ineq',fun=constraints,jac=jac)],
                     options=dict(maxiter=350,ftol=1e-12,disp=False))
            steps+=res.nit
            x=self.project(res.x[:self.d])
            gap,direction,v=self.support(x)
            if v>best[0]:
                best=(v,x.copy(),gap)
            if gap<1e-8:
                break
            line=minimize_scalar(lambda t:-self.assess((1-t)*x+t*direction)[0],bounds=(0.,1.),
                                 method='bounded',options=dict(xatol=1e-13))
            x=self.project((1.-line.x)*x+line.x*direction)
        v,x,gap=best
        require((self.A@x<=self.B+1e-12).all() and (x>=0.).all(),'admissible')
        return x,dict(value=float(v),gap=float(gap),steps=int(steps),attempts=attempt+1)
