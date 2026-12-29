"""Independent simulator. Decisions only see the separate frame method."""
from dataclasses import dataclass
import numpy as np

T = 36
DEN = 1<<16
LANES = np.arange(1,5)
FAMILIES = ("drift","reset","outages","rotating")
DELAYS = ("now","mixed","slow")


def need(ok,label):
    if not ok:
        raise ValueError(label)


@dataclass(frozen=True)
class Cohort:
    rates: np.ndarray
    success: np.ndarray
    price: np.ndarray
    legal: np.ndarray
    lag: np.ndarray
    discount: np.ndarray
    families: int

    def frame(self,t,past):
        n = len(self.lag)
        need(past.shape==(n,t),"prefix only")
        due = t-1-self.lag
        obs = np.zeros((n,4),"<f4")
        if t:
            row,lane = np.nonzero(due>=0)
            src = due[row,lane]
            choose = past[row,src]==lane+1
            i,j,k = row[choose],src[choose],lane[choose]
            obs[i,k] = 2*self.success[i,j,k]-1
        return obs,self.price[:,t]/DEN,self.legal[:,t].copy(),self.lag.copy(),self.discount/DEN

    def score(self,moves):
        mask = moves[...,None]==LANES
        need(moves.shape==self.price.shape[:2] and moves.dtype==np.int8 and
             ((moves>=0)&(moves<=4)).all() and not (mask&~self.legal).any(),"invalid decision")
        charges = (mask*self.price).sum(axis=(1,2))
        gross = (mask*self.success*self.discount[:,None]).sum(axis=(1,2))
        net = gross-charges
        value = self.rates*self.discount[:,None]-self.price
        optimum = np.maximum(0,np.where(self.legal,value,-np.inf).max(axis=-1))
        chosen = (mask*value).sum(axis=-1)
        delivered = mask&(np.arange(T)[None,:,None]+1+self.lag[:,None,:]<T)
        return net,dict(per_tick=float(net.sum()/(moves.size*DEN)),active=int(mask.sum()),
                        successful=int((mask*self.success).sum()),gross=int(gross.sum())/DEN,
                        charged=int(charges.sum())/DEN,seen_before_end=int(delivered.sum()),
                        regret=float(np.mean(optimum-chosen)/DEN))


def cohort(seed,groups,reps):
    need(groups in (3,4) and reps>0,"balanced groups")
    rng = np.random.default_rng(seed)
    p,delay = [],[]
    for kind in range(groups):
        for lags in ([0,0,0,0],[0,1,3,5],[2,3,5,7]):
            for _ in range(reps):
                delay.append(rng.permutation(lags))
                base = rng.permutation([.17,.36,.65,.86])
                t = np.arange(T)[:,None]
                if kind==0:
                    prob = .5+.38*np.sin(t/7+rng.uniform(0,2*np.pi,4))
                elif kind==1:
                    prob = [base]
                    for _ in range(T-1):
                        prob.append(np.where(rng.random(4)<.08,rng.uniform(.07,.93,4),prob[-1]))
                    prob = np.array(prob)
                elif kind==2:
                    starts = rng.integers(2,26,size=4)
                    prob = np.where((t>=starts)&(t<starts+9),.05,base)
                else:
                    prob = np.stack([np.roll(base,j//6) for j in range(T)])
                p.append(prob)
    lag = np.asarray(delay,dtype=int)
    discount = np.rint(DEN*np.exp2(-lag/4.)).astype(np.int64)
    p = np.stack(p)
    hit = (rng.random(p.shape)<p).astype("i1")
    legal = rng.random(p.shape)<.88
    charge = np.rint(DEN*rng.uniform(.04,.68,p.shape)).astype(np.int64)
    for x in (p,hit,charge,legal,lag,discount):
        x.setflags(write=False)
    return Cohort(p,hit,charge,legal,lag,discount,groups)
