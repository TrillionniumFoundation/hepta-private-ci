"""A full-history F64 competitor with one latent scalar per shared process."""
import numpy as np
from .ordered import Ordered,graph,check
from ..generation_20261228.actor import Small
from ..reprice_20261228.policy import Changes


class Bayes:
    def __init__(self,n):
        self.n = n
        self.history = []

    def observe(self,obs,lag):
        self.history.append(obs.copy())
        n,t = self.n,len(self.history)-1
        means = np.zeros((n,6))
        mass = np.full((n,3),1./3.)
        signs = np.array([1.,-1.,1.,-1.])
        # The read-only competitor revisits source order from zero using the visible prefix.
        recorded = np.stack(self.history,axis=1)
        ix = np.arange(n)
        for s in range(t):
            arrived = s+1+lag
            received = recorded[ix[:,None],np.minimum(t,arrived),np.arange(4)]*(arrived<=t)
            lane = np.abs(received).argmax(axis=1)
            y = received[ix,lane]
            evidence = np.column_stack((signs[lane]*y,y,y))*.625
            live = np.column_stack((means[:,0],means[:,1],means[ix,2+lane]))
            likelihood = 1+evidence*live
            mass *= likelihood
            mass /= mass.sum(axis=1,keepdims=True)
            new = (live+evidence)/likelihood
            means[:,0:2] = new[:,0:2]
            means[ix,lane+2] = new[:,2]
            means *= .875
        credit = mass[:,0,None]*means[:,0,None]*signs+mass[:,1,None]*means[:,1,None]
        return .5+.3125*(credit+means[:,2:]*mass[:,2,None])


class Cheap:
    def __init__(self,n,kind):
        self.kind = kind
        if kind=="float_bayes":
            self.model = Bayes(n)
        elif kind in ("independent","static","ordered","compact_mix"):
            self.model = Ordered(n,graph(),mode=kind)
        if kind in ("ema","beta","compact","compact_mix"):
            self.small = Small(n,kind if kind in ("ema","beta") else "compact",None)
        if kind=="change":
            self.model = Changes(n)

    def score(self,frame):
        obs,lag,d,fee,ok = frame
        if self.kind=="change":
            p = self.model.predict(obs,lag)
        elif self.kind in ("ema","beta","compact","compact_mix"):
            p,_ = self.small.score(obs,np.zeros_like(fee),ok)
            if self.kind=="compact_mix":
                p = p*.125+.875*self.model.observe(obs,lag)
        else:
            p = self.model.observe(obs,lag)
        check(np.isfinite(p).all(),"credit")
        return p*d-fee
