"""Online conditional probability updates and a separate batched, shifted-prefix verifier."""
import math
import numpy as np
from scipy.signal import lfilter
from scipy.special import softmax
from local import Local,EXPERTS,ROLES,FADING,need

K=len(EXPERTS)
GATES=('window_bayes','file_bayes','role_bayes','role_decay')
EXTRA=('online','direct_online','no_role','no_name','old_bayes','pilot_best')
METHODS=EXPERTS+GATES+EXTRA
REGRET=math.log(K*len(GATES))


class Editor:
    """One writer, one file. No waveform, words, or raw text carried to the next window."""
    def __init__(self,weights,direct=False):
        need(type(direct) is bool,'projection switch')
        self.weights=weights
        self.which=int(direct)
        self.file=np.zeros(K)
        self.role=np.zeros((len(ROLES),K))
        self.fade=np.zeros_like(self.role)
        self.cold=np.zeros(K)
        self.master=np.zeros(len(GATES))
        self.local=None
        self.pending=None
        self.position=320

    @property
    def selector_bytes(self):
        return sum(a.nbytes for a in (self.file,self.role,self.fade,self.cold,self.master))

    def start(self,prefix,first):
        need(self.position==320 and self.pending is None,'unfinished previous window')
        local=Local(prefix,self.weights)
        local.observe(first)
        self.local=local
        self.cold.fill(0)
        self.master.fill(0)
        self.position=0

    def distribution(self):
        need(self.pending is None and self.position<320,'missing window or pending prediction')
        r,probs=self.local.experts()
        experts=probs[self.which]
        selectors=np.stack((self.cold,self.file,self.role[r],self.fade[r]))
        policies=softmax(selectors,axis=1)@experts
        pred=softmax(self.master)@policies
        need(np.min(pred)>0 and abs(pred.sum()-1)<1e-12,'online distribution')
        self.pending=(r,experts,policies,pred)
        return pred.copy()

    def reveal(self,y):
        need(self.pending is not None and type(y) is int and 0<=y<=255,'pending outcome byte')
        r,expert,policies,pred=self.pending
        change=np.log(expert[:,y])
        self.file+=change
        self.cold+=change
        self.role[r]+=change
        self.fade[r]=FADING*self.fade[r]+change
        self.master+=np.log(policies[:,y])
        self.local.observe(y)
        self.pending=None
        self.position+=1
        return -math.log(float(pred[y]))


def ordinary(p,axis=0,rho=1.):
    """Use the shift of cumulative likelihood, never a sum that includes this target."""
    need(p.ndim>=2 and 0<=axis<p.ndim-1,'posterior axis')
    a=np.moveaxis(p,axis,0)
    history=np.zeros_like(a)
    if len(a)>1:
        logs=np.log(a[:-1])
        history[1:]=(np.cumsum(logs,axis=0) if rho==1 else lfilter([1.],[1.,-rho],logs,axis=0))
    posterior=softmax(history,axis=-1)
    return np.moveaxis((posterior*a).sum(-1),0,axis)


def policies(p,roles):
    n,t,paths,k=p.shape
    window=ordinary(p,1)
    rows=p.reshape(-1,paths,k)
    labels=roles.ravel()
    global_pred=ordinary(rows).reshape(n,t,paths)
    per_role=np.empty((n*t,paths))
    discount=np.empty_like(per_role)
    for r in range(len(ROLES)):
        where=labels==r
        if not where.any():continue
        per_role[where]=ordinary(rows[where])
        discount[where]=ordinary(rows[where],rho=FADING)
    return np.stack((window,global_pred,per_role.reshape(n,t,paths),
                     discount.reshape(n,t,paths)),axis=-1)


def score(roles,p):
    n=len(p)
    need(n>=2 and p.shape==(n,320,2,K) and roles.shape==(n,320)
         and roles.dtype==np.uint8 and roles.max()<len(ROLES)
         and np.isfinite(p).all() and p.min()>0 and p.max()<=1.,'expert profile')
    mid=n//2
    # Physical, direct and an ablation replacing the name expert with a copy of half16.
    all_p=np.concatenate((p,p[:,:,:1]),axis=2)
    all_p[:,:,2,-1]=p[:,:,0,7]
    pred=policies(all_p,roles)
    online=ordinary(pred,axis=1)
    simpler=ordinary(pred[:,:,0,:2],axis=1)
    old=ordinary(p[:,:,0,:5].reshape(n*320,5)).reshape(n,320)
    pilot=int(np.argmin(-np.log(p[:mid,:,0]).sum((0,1))))
    extras=np.stack((online[:,:,0],online[:,:,1],simpler,online[:,:,2],old,p[:,:,0,pilot]),axis=-1)
    loss=-np.log(np.concatenate((p[:,:,0],pred[:,:,0],extras),axis=2))
    cumulative=loss.cumsum(axis=1)
    i=METHODS.index('online')
    gap=cumulative[:,:,i]-cumulative[:,:,:K].min(axis=2)
    controller_gap=cumulative[:,:,i]-cumulative[:,:,K:K+len(GATES)].min(axis=2)
    need(gap.max()<=REGRET+1e-8 and controller_gap.max()<=math.log(len(GATES))+1e-8,'regret')
    # The pilot-only static choice is valid for the second part exclusively.
    record=dict(pilot_winner=EXPERTS[pilot],pilot_windows=mid,test_windows=n-mid,
                max_prefix_gap=float(gap.max()),max_controller_gap=float(controller_gap.max()))
    return loss[mid:],record
