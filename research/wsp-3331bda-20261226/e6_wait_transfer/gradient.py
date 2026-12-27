"""Train one WAIT bias through a stochastic policy on the released TRAIN graph."""
from ENV import *
from scipy.special import expit
from scipy.optimize import minimize

TEMPS=(6,10,14,18,22,26,30,34)
PENALTIES=(0,8)
EPS=2.**-17
MAX=48


def paths(f,w,m):
    # Only legal WAIT and the best non-WAIT action can have positive
    # probability. Each leaf weight omits these Bernoulli factors.
    actor=w.Policy(m)
    rows=[];original=[]
    signs=np.zeros(6)
    gaps=np.zeros(6)
    positions=0
    for i in range(128):
        graph,o,_=w.entries[f'{i:04d}']
        count=Counter()
        scorer=f.e.DynamicActions('train',actor,o['public'],o['states'],o['masks'],w.legal,w.argmax,count)
        raw,reached=f.verify.forward(graph,scorer,count)
        metrics=f.verify.metrics(raw)
        original.append([float(metrics[k])for k in ('mean','risk','calls')])
        known={}
        def visit(j,p,charge):
            t=graph['ticks'][j]
            if j not in known:
                q=actor.predict(o['public'],o['states'][j])['q']
                legal=graph['masks'][j]
                rival=max((k for k in range(6)if k!=1 and legal[k]),key=lambda k:q[k])
                known[j]=rival,float(q[1]-q[rival]),bool(legal[1])
            other,gap,active=known[j]
            for a in ((1,other)if active else(other,)):
                if active:
                    signs[t]=1. if a==1 else -1.
                    gaps[t]=gap
                def finish(x,q):
                    if q:rows.append((i,float(x),t+1,float(q),signs.copy(),gaps.copy()))
                if a==0:finish(-charge,p)
                elif a in (4,5):
                    s=graph['posterior'][j]
                    correct=s if a==5 else 1-s
                    finish(1-charge,p*correct)
                    finish(-1-charge,p*(1-correct))
                else:
                    for chance,k,cost in graph['edges'][j][a]:
                        if chance:visit(k,p*chance,charge+cost)
                if active:signs[t]=gaps[t]=0.
        visit(0,F(1),F(0))
        assert not signs.any()
        positions+=len(known)
    return rows,np.asarray(original),positions


class Smooth:
    def __init__(self,f,w,m):
        data,base,n=paths(f,w,m)
        self.positions=n
        i,x,c,p,s,g=zip(*sorted(data,key=lambda q:(q[0],q[1])),strict=True)
        self.ids=np.asarray(i,dtype=int)
        self.x=np.asarray(x)
        self.c=np.asarray(c,dtype=float)
        self.prior=np.asarray(p)
        self.s=np.stack(s)
        self.g=np.stack(g)
        self.base=base
        self.starts=np.flatnonzero(np.r_[True,np.diff(self.ids)!=0])
        assert len(self.starts)==128
        self.order=np.argsort(self.x,kind='stable')
        self.loss=-self.x
        self.n=len(self.ids)

    def terms(self,signal):
        return np.add.reduceat(signal,self.starts)

    def cost(self,z,tau,penalty):
        logits=(self.g/tau+z)*self.s
        prob=expit(logits)
        mass=self.prior*np.prod(np.where(self.s==0.,1.,prob),axis=1)
        # Reverse the product through each sigmoid. This avoids division
        # by a saturated probability at very low temperatures.
        deriv=mass*np.sum((1.-prob)*self.s,axis=1)
        assert abs(self.terms(mass)-1).max()<3.e-11 and abs(self.terms(deriv)).max()<1.e-10
        order=self.order
        k=np.searchsorted(np.cumsum(mass[order]),6.4)
        eta=self.loss[order[k]]
        reward=self.x-.01*self.c-5*np.maximum(self.loss-eta,0.)
        value=.25*eta-(mass@reward)/128.
        grad=-(deriv@reward)/128.
        if penalty:
            prefix=np.cumsum(mass)
            cdf=prefix-np.r_[0.,prefix[self.starts[1:]-1]][self.ids]
            eta=np.maximum.reduceat(np.where(cdf>=.05,self.loss,-np.inf),self.starts)
            assert np.isfinite(eta).all()
            hinge=np.maximum(self.loss-eta[self.ids],0.)
            violations=np.stack((self.base[:,0]-self.terms(mass*self.x),
                         .25*(eta+20*self.terms(mass*hinge)-self.base[:,1]),
                         .01*(self.terms(mass*self.c)-self.base[:,2])))
            slopes=np.stack((-self.terms(deriv*self.x),5*self.terms(deriv*hinge),.01*self.terms(deriv*self.c)))
            value+=penalty*EPS*np.logaddexp(0,violations/EPS).sum()/128
            grad+=penalty*(expit(violations/EPS)*slopes).sum()/128
        return float(value),float(grad)


class Stop(Exception):pass


def phase(cost,tau,penalty,x0):
    history=[]
    def value(q):
        if len(history)>=MAX:raise Stop()
        objective,g=cost(float(q[0]),tau,penalty)
        assert math.isfinite(objective)and math.isfinite(g)
        history.append((objective,float(q[0]),g))
        return objective,np.array([g])
    try:
        result=minimize(value,np.array([x0/tau]),bounds=[(-1/tau,1/tau)],
         method='L-BFGS-B',jac=True,options=dict(maxiter=20,maxls=28,maxfun=MAX,ftol=1.e-15,gtol=1.e-12))
        status=int(result.status)
    except Stop:status=-1
    objective,z,g=min(history,key=lambda row:row[0])
    return z*tau,dict(calls=len(history),status=status,value=objective,gradient=g)


def fit(f,w,m):
    smooth=Smooth(f,w,m)
    errors=[]
    for penalty in PENALTIES:
        for z in (-.197,.083):
            h=2.**-19
            fd=(smooth.cost(z+h,2.**-6,penalty)[0]-smooth.cost(z-h,2.**-6,penalty)[0])/(2*h)
            g=smooth.cost(z,2.**-6,penalty)[1]
            errors.append(abs(fd-g))
    assert max(errors)<1.e-6
    rows=[]
    for lam in PENALTIES:
        start=0.
        for b in TEMPS:
            initial=start
            for kind,z in (('warm',initial),('cold',0.)):
                if kind=='cold'and initial==0.:continue
                x,stats=phase(smooth.cost,2.**(-b),lam,z)
                if kind=='warm':start=x
                rows.append(dict(temperature=b,penalty=lam,kind=kind,delta=x,**stats))
    return dict(states=smooth.positions,terminal_terms=smooth.n,gradient_error=max(errors),steps=rows,
                calls=sum(r['calls']for r in rows))


if __name__=='__main__':
    f,w=open_train()
    logs={}
    for key,m in sources(f).items():
        v=fit(f,w,m)
        print(key,{k:q for k,q in v.items()if k!='steps'},Counter(r['status']for r in v['steps']),flush=True)
        logs[key]=v
    write('proposals.json',logs)
