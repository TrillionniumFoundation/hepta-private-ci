"""Matched direct fits, neural residual backpropagation, and gradients of the identical ridge objective."""
import numpy as np

from massive_data import FRONT,N
from massive_panel import require
from massive_prior import WEIGHTS,SCALE,direct,score_dev

NEURAL = ("L","B")
TYPES = ("R","A",*NEURAL)
MULTIPLIER = (1,4,16,64)
EPOCHS = (1,4,16,80)


class BP:
    def __init__(self,key,d):
        require(key in NEURAL and d==64,"network")
        self.key = key
        self.step = 0
        if key=="B":
            rng = np.random.Generator(np.random.PCG64(9300))
            self.params = [rng.normal(size=(d,32))/8,np.zeros((32,60)),np.zeros(60)]
        else:
            self.params = [np.zeros((d,60))]
        self.m = [np.zeros_like(v) for v in self.params]
        self.v = [np.zeros_like(v) for v in self.params]

    def scores(self,x,initial):
        if self.key=="L":
            return initial+x@self.params[0]
        w,k,b = self.params
        return initial+np.tanh(x@w)@k+b

    def gradients(self,x,initial,onehot):
        if self.key=="L":
            score = initial+x@self.params[0]
        else:
            w,k,b = self.params
            h = np.tanh(x@w)
            score = initial+h@k+b
        p = np.exp(score-score.max(axis=1,keepdims=True))
        dz = (p/p.sum(axis=1,keepdims=True)-onehot)/len(x)
        if self.key=="L":
            return [x.T@dz]
        return [x.T@((dz@k.T)*(1-h*h)),h.T@dz,dz.sum(axis=0)]

    def reach(self,x,initial,onehot,n):
        require(n>=self.step,"epoch")
        while self.step<n:
            update = self.gradients(x,initial,onehot)
            self.step+=1
            for i,g in enumerate(update):
                self.m[i] = .9*self.m[i]+.1*g
                self.v[i] = .999*self.v[i]+.001*g*g
                self.params[i]-=.02*self.m[i]/(1-.9**self.step)/(np.sqrt(self.v[i]/(1-.999**self.step))+1e-8)


def scoring(model,x):
    prior,bp = model
    start = x@prior
    return start if bp is None else bp.scores(x,start)


def once(key,pair,z,y,prior):
    a,b = pair
    if key in NEURAL:
        net = BP(key,z.shape[1])
        base = a*prior
        net.reach(z,z@base,np.eye(60)[y],b)
        return base,net
    require(key in ("R","A"),"method")
    w = direct(z,y,prior,"shift" if key=="R" else "add",a,b)
    return w,None


def grid(key,z,y,p,dev,truth,owner):
    require(len(dev)==len(truth)==FRONT-N and key in TYPES,"development")
    table = []
    def add(pair,m):
        total,weakest,counts = score_dev(scoring(m,dev),truth,owner)
        table.append([*pair,total,weakest,counts])
    if key in NEURAL:
        onehot = np.eye(60)[y]
        for a in MULTIPLIER:
            base = a*p
            start = z@base
            net = BP(key,len(p))
            for b in EPOCHS:
                net.reach(z,start,onehot,b)
                add((a,b),(base,net))
    else:
        for a in WEIGHTS:
            for b in SCALE:
                add((a,b),once(key,(a,b),z,y,p))
    best = min(table,key=lambda r:(-r[2],-r[3],r[0],r[1]))
    require(len(table)==16,"budget")
    return dict(chosen=best[:2],score=best[2:4],table=table)


def choose(reports):
    return max(NEURAL,key=lambda k:reports[k]["score"])


def spectrum(z,y,lam):
    # The unit convention is half the regularized sum of squares.
    normal = z.T@z+lam*np.eye(z.shape[1])
    rhs = z.T@np.eye(60)[y]
    values = np.linalg.eigvalsh(normal)
    mu,high = float(values[0]),float(values[-1])
    require(high>=mu>0,"conditioning")
    return normal,rhs,2/(mu+high),mu,high


def identical(z,y,p,pair,reference):
    lam,beta = pair
    a,b,eta,mu,L = spectrum(z,y,lam)
    w = beta*p
    b+=lam*w
    require(np.max(abs(a@reference-b))<1e-9,"direct")
    start = float(np.max(abs(w-reference)))
    step = 0
    prev = start
    first = None
    while prev>1e-8:
        before = prev
        w = w+eta*(b-a@w)
        step+=1
        prev = float(np.max(abs(w-reference)))
        if step==1:
            first = w.copy()
        require(step<10000,"limit")
    require(step>0 and before>1e-8,"first crossing")
    rho = (L-mu)/(L+mu)
    return w,first,dict(steps=step,first_error=float(np.max(abs(first-reference))),initial=start,
                        previous=before,final=prev,mu=mu,L=L,rate=eta,contraction=rho)


def fixed_steps(z,y,p,pair,steps):
    # Replay a previously measured step budget. No checking of direct weights in the timed loop.
    lam,beta = pair
    a,b,eta,_,_ = spectrum(z,y,lam)
    w = beta*p
    b+=lam*w
    for i in range(steps):
        w = w+eta*(b-a@w)
    return w,None
