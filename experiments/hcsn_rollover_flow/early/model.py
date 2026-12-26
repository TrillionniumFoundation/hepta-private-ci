"""Single-segment HAR stream. No input from later segments is held by this class."""
import csv
from pathlib import Path
import numpy as np
from scipy.linalg import cho_factor,cho_solve
from adaptive.fit import GAIN,fit_layer,head
from flow.kernel import terms,DT,EPS

HERE=Path(__file__).resolve().parent
ENCODERS=('hx','poly','leak','quadratic','linear')
RECURRENT=('hx','poly','leak')
HEADS=('ridge','rbf')
T=8
K=6


def encoder(x,y,mode):
    if mode not in RECURRENT:
        return [],0.
    with (HERE.parent/'adaptive'/'har_lock.csv').open()as f:
        amp=next(float(r['amplitude'])for r in csv.DictReader(f)if r['mode']==mode)
    layers=[]
    for _ in range(2):
        w,x=fit_layer(x,y,mode,amp)
        layers.append(w)
    return layers,amp


class Stream:
    def __init__(self,mode,layers,n):
        self.mode=mode
        self.layers=layers
        self.t=0
        self.state=[]
        d=12
        for w in layers:
            s=np.zeros((n,w.shape[1]))
            h=np.broadcast_to(terms(s,mode,GAIN)[1],s.shape).copy()
            self.state.append((np.zeros((n,d)),s,h))
            d=w.shape[1]
        self.total=np.zeros((n,d))
        self.sq=np.zeros((n,d))
        if mode=='quadratic':
            self.ij=np.triu_indices(d)
            self.prev=np.zeros((n,d))
            self.mom=np.zeros((n,len(self.ij[0])))
            self.inc=np.zeros_like(self.mom)

    def retain(self,mask):
        self.state=[tuple(arr[mask]for arr in last)for last in self.state]
        self.total=self.total[mask]
        self.sq=self.sq[mask]
        if self.mode=='quadratic':
            self.prev=self.prev[mask]
            self.mom=self.mom[mask]
            self.inc=self.inc[mask]

    def step(self,z):
        assert z.ndim==2 and z.shape==(len(self.total),12)
        self.t+=1
        for j,w in enumerate(self.layers):
            prev,s,h=self.state[j]
            u=np.column_stack((z,prev,np.ones(len(z))))@w
            scale,r,*_=terms(s,self.mode,GAIN)
            sn=s+DT*(-scale*s-r+h+u)
            hn=h+DT*EPS*(r-h)
            self.state[j]=(z,sn,hn)
            z=sn
        self.total+=z
        mean=self.total/self.t
        if self.mode=='quadratic':
            i,j=self.ij
            self.mom+=z[:,i]*z[:,j]
            if self.t>1:
                delta=z-self.prev
                self.inc+=delta[:,i]*delta[:,j]
            self.prev=z
            return np.column_stack((mean,self.mom/self.t,self.inc/max(self.t-1,1)))
        self.sq+=z*z
        return np.column_stack((mean,np.sqrt(np.maximum(self.sq/self.t-mean*mean,0.)+1.e-6),z))


def design(z):
    return np.column_stack((z,np.ones(len(z))))


def gaussian(x,centers,center_norms):
    v=x@centers.T
    v-=.5*np.sum(x*x,axis=1,keepdims=True)
    v-=.5*center_norms[None,:]
    np.minimum(v,0.,out=v)
    np.exp(v,out=v)
    return v


def fit_head(train,labels,val,target,kind):
    if kind=='ridge':
        pen,w=head(design(train),labels,design(val),target)
        return pen,(w,)
    # Same full-kernel rule at every prefix. Penalty fixed from the earlier
    # full-window HAR development comparison.
    pen=.1
    mu=train.mean(0)
    scale=np.maximum(train.std(0),1.e-5)*np.sqrt(train.shape[1])
    centers=(train-mu)/scale
    norm=np.sum(centers*centers,axis=1)
    gram=gaussian(centers,centers,norm)
    gram.flat[::len(gram)+1]+=pen
    offset=labels.mean(0)
    alpha=cho_solve(cho_factor(gram.T,overwrite_a=True,check_finite=False),
                    labels-offset,check_finite=False)
    return pen,(mu,scale,centers,norm,offset,alpha)


def apply(z,weights):
    if len(weights)==1:
        return design(z)@weights[0]
    mu,scale,centers,norm,offset,alpha=weights
    return gaussian((z-mu)/scale,centers,norm)@alpha+offset


def margins(pred):
    top=np.partition(pred,-2,axis=-1)
    return top[...,-1]-top[...,-2]


def fit(x,y,n,mode):
    layers,amp=encoder(x[:n],y[:n],mode)
    stream=Stream(mode,layers,len(x))
    kinds=HEADS if mode!='linear' else HEADS[:1]
    bank={k:[] for k in kinds}
    val={k:[] for k in kinds}
    records=[]
    for t in range(T):
        f=stream.step(x[:,t])
        for kind in kinds:
            pen,w=fit_head(f[:n],y[:n],f[n:],y[n:],kind)
            z=apply(f[n:],w)
            bank[kind].append(w)
            val[kind].append(z)
            records.append(dict(model=mode+'/'+kind,step=t+1,penalty=pen,amplitude=amp,
                                encoder=sum(a.size for a in layers),head=sum(a.size for a in w),
                                val_risk=np.mean(np.sum((z-y[n:])**2,axis=1))))
    return layers,bank,{k:np.stack(v,axis=1)for k,v in val.items()},records


def prefix(x,mode,layers,heads):
    stream=Stream(mode,layers,len(x))
    return np.stack([apply(stream.step(x[:,j]),heads[j])for j in range(x.shape[1])],axis=1)


def stop(x,mode,layers,heads,thresholds,deadline=T):
    # Evaluate live windows alone. The caller may feed any matching frame
    # source; only one time slice is read per pass through this loop.
    state=Stream(mode,layers,len(x))
    alive=np.arange(len(x))
    scores=np.empty((len(x),K))
    steps=np.zeros(len(x),int)
    accepted=np.zeros(len(x),bool)
    for j in range(deadline):
        z=apply(state.step(x[alive,j,:]),heads[j])
        done=margins(z)>=thresholds[alive]
        take=done if j+1<deadline else np.ones_like(done)
        ids=alive[take]
        scores[ids]=z[take]
        steps[ids]=j+1
        accepted[ids]=done[take]
        if take.all():
            break
        if take.any():
            alive=alive[~take]
            state.retain(~take)
    assert (steps>=1).all()
    return scores,steps,accepted
