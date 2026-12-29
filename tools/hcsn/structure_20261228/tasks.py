"""Schedules, latent variables and costs stay outside the agents."""
from dataclasses import dataclass
import numpy as np
from .ordered import check

T = 32
NAMES = ("signed","common","independent","paired","crossed","switch")
TIMES = ("immediate","mixed","slow")
SCALE = 1<<16


@dataclass(frozen=True)
class Tasks:
    eligible: np.ndarray
    charges: np.ndarray
    delay: np.ndarray
    discount: np.ndarray
    events: np.ndarray
    p: np.ndarray

    def frame(self,prefix):
        t = prefix.shape[1]
        now = t-1-self.delay
        obs = np.zeros(self.delay.shape,"<f4")
        if t:
            i,j = np.nonzero(now>=0)
            s = now[i,j]
            chosen = prefix[i,s]==j+1
            i,j,s = i[chosen],j[chosen],s[chosen]
            obs[i,j] = 2*self.events[i,s,j]-1
        return obs,self.delay.copy(),self.discount/SCALE,self.charges[:,t]/SCALE,self.eligible[:,t].copy()

    def utility(self,actions):
        mask = actions[:,:,None]==np.arange(1,5)
        check(np.all(~mask|self.eligible) and actions.dtype=="i1" and
              np.all((actions>=0)&(actions<=4)),"invalid actions")
        charge = (mask*self.charges).sum(axis=(1,2))
        gain = (mask*self.events*self.discount[:,None]).sum(axis=(1,2))
        net = gain-charge
        expected = self.p*self.discount[:,None]-self.charges
        best = np.maximum(0.,np.where(self.eligible,expected,-np.inf).max(axis=2))
        return net,dict(net=float(net.sum()/(actions.size*SCALE)),gross=float(gain.sum()/SCALE),
                        fees=float(charge.sum()/SCALE),success=int((mask*self.events).sum()),
                        active=int(mask.sum()),regret=float((best-(mask*expected).sum(axis=2)).mean()/SCALE))


def latent(seed,k,reps):
    check(k in (4,6) and reps>0,"schedule")
    rng = np.random.default_rng(seed)
    delay,p = [],[]
    def chains():
        z = 2*rng.integers(0,2,4)-1
        transition = np.where(rng.random((T-1,4))<1./16,-1,1)
        return np.vstack((z,z*np.cumprod(transition,axis=0)))
    for name in NAMES[:k]:
        for lags in ((0,0,0,0),(0,1,3,5),(1,2,4,5)):
            for _ in range(reps):
                delay.append(rng.permutation(lags))
                z = chains()
                contrast = z[:,0:1]*np.array([1,-1,1,-1])
                values = {"signed":contrast,"common":np.tile(z[:,0:1],(1,4)),
                          "independent":z,"paired":z[:,[0,0,1,1]],
                          "crossed":z[:,0:1]*np.array([1,1,-1,-1]),
                          "switch":np.vstack([contrast[:T//2],z[T//2:]])}
                p.append(.5+.3125*values[name])
    lag = np.array(delay)
    d = np.rint(SCALE*np.exp2(-lag/5.)).astype(np.int64)
    prob = np.array(p)
    y = (rng.random(prob.shape)<prob).astype("i1")
    c = np.rint(SCALE*rng.uniform(.08,.62,prob.shape)).astype(np.int64)
    ok = rng.random(prob.shape)<.85
    for x in (lag,d,prob,y,c,ok):
        x.setflags(write=False)
    return Tasks(ok,c,lag,d,y,prob)
