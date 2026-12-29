"""Edit all four scales as actual matrix fields on a fixed protected codebook."""
import numpy as np
from controller import PRIOR,normalized,check
from stem import SIZES,F,digest
from infer import verified_model


def logits(p):
    v=np.log(p)
    return v-v.mean(axis=-1,keepdims=True)


def softmax(x):
    return normalized(np.exp(x-x.max()))


class Field:
    def __init__(self,size,op=None):
        base=verified_model(size)
        x=np.zeros((33,1,32),dtype=F)
        x[:32,0]=np.eye(32)
        self.H=base.run(x,native=op)[0][:,0]
        h=self.H.astype('d')
        self.dual=np.linalg.pinv(h,rcond=1e-12)
        check(np.max(abs(h@self.dual-np.eye(33)))<1e-10,'dual')
        self.original=(logits(PRIOR).T@self.dual[:,:32].T).astype(F)
        self.identity=dict(preset=size,head=digest(base.head),key=digest(self.H),
            initial=digest(self.original),norm=float(np.linalg.norm(self.original.astype('d'))),
            condition=float(np.linalg.cond(h)))
        self.reset()

    def reset(self):
        self.W=self.original.copy()
        self.targets=np.vstack([logits(PRIOR),np.zeros(6)])
        self.peak=self.energy=self.max_change=self.last_error=0.
        self.writes=self.changed=0

    def forecast(self,j,p):
        check(type(j)==int and 0<=j<32 and p.shape==(6,) and (p>0).all() and
              abs(p.sum()-1)<1e-12,'target')
        desired=logits(p)
        old=self.W.astype('d')
        previous=old@self.H[j].astype('d')
        # Minimum-Frobenius-norm increment; left and right factors are independent.
        new=(old+np.outer(desired-previous,self.dual[:,j])).astype(F)
        delta=new.astype('d')-old
        norm2=float((delta**2).sum())
        self.max_change=max(self.max_change,norm2**.5)
        self.energy+=norm2
        self.writes+=1
        self.changed+=int(norm2>0)
        self.W=new
        self.targets[j]=desired
        raw=(self.W@self.H[j]).astype('d')
        self.last_error=float(abs(raw-desired).max())
        self.peak=max(self.peak,self.last_error)
        check(np.isfinite(raw).all(),'nonfinite physical output')
        return softmax(raw)

    def inspect(self):
        err=abs(self.H.astype('d')@self.W.astype('d').T-self.targets)
        return dict(writes=self.writes,changed=self.changed,total_energy=self.energy,
            maximum_norm=self.max_change,maximum_target_error=self.peak,
            terminal_error=float(err.max()),terminal_silent_error=float(err[-1].max()),
            within_tolerance=bool(max(err.max(),self.peak)<2e-5),sha256=digest(self.W))
