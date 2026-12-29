"""A keyed FP32 edit on a frozen, HIA-verified byte projection."""
from selection import *
import sys,struct
import numpy as np
from scipy.special import softmax
sys.path.insert(0,str(ROOT.parent/'causal_bytes_20261229'))
from byte_model import load,digest,Native,events

FACTOR=np.array([1/16,1/8,1/4,1/2,1],dtype='f')
STRENGTH=(16,8,4,2,1)
LAGS=(0,32,128,256)
ARMS=('correct','wrong','absent','unit','frozen','fixed','fixed_wrong')
SIZES=('0.1B','0.5B','1B')


def parent(size,engine):
    m,f,w=load(size)
    h=np.concatenate([m.run(events(np.arange(k,min(m.d,k+128))[:,None]),
                            native=engine)[0][:,0,:] for k in range(-1,m.d,128)])
    z=h[1:]@w.T
    meta=json.loads((ROOT.parent/'causal_bytes_20261229/results'/size/'build.json').read_bytes())
    check(digest(w)==meta['matrix'] and digest(h.astype('d'))==meta['keys'],'physical identity')
    error=float(abs(z-f.y).max())
    check(error<2e-5,'physical response')
    return f,softmax(z.astype('d'),axis=1),softmax(f.y.astype('d'),axis=1),dict(
        head=digest(w),keys=meta['keys'],max_abs_logit_error=error)


class Prefix:
    """The constructor is the only writer. The address contains only past bytes."""
    def __init__(self,raw):
        check(type(raw) is bytes and len(raw)==64,'prefix')
        by={}
        writes=[]
        for j in range(1,len(raw)):
            for k in range(1,min(j,5)+1):
                key=raw[j-k:j]
                writes.append((by.setdefault(key,len(by)),raw[j],k-1))
        check(len(writes)==305,'support')
        u,v,l=zip(*writes)
        self.index=by
        self.w=np.zeros((len(by),256),'<f4')
        np.add.at(self.w,(list(u),list(v)),FACTOR[list(l)])
        self.w.flags.writeable=False
        self.mass=self.w.sum(1)
        check(self.mass.sum()==sum((63-j)*f for j,f in enumerate(FACTOR)),'mass')

    def wire(self):
        # Plaintext derivative. Do not distribute or use as a public run artifact.
        return b''.join(bytes([len(key)])+key+self.w[i].tobytes() for key,i in self.index.items())


def evidence(prefixes,common):
    """Sufficient statistics for evaluating lazy distributions. No tuning."""
    out=np.zeros((320,5,3,2),dtype='<f4')
    past={}
    for i in range(320):
        keys=[common[i+1-k:i+1] for k in range(1,min(i+1,5)+1)]
        # Snapshot references before reading the next target.
        terms=[(past.get(key),*(p.index.get(key) for p in prefixes)) for key in keys]
        y=common[i+1]
        for k,(key,(rec,left,right)) in enumerate(zip(keys,terms,strict=True)):
            if rec is not None:out[i,k,0]=rec[0],rec[1].get(y,0)
            for j,r in enumerate((left,right)):
                if r is not None:out[i,k,j+1]=prefixes[j].mass[r],prefixes[j].w[r,y]
            row=past.setdefault(key,[0,{}])
            row[0]+=1
            row[1][y]=row[1].get(y,0)+1
    return out


def mixed(loss,base):
    # Marginal code length. Increment at step t depends on losses only through t.
    s=loss.cumsum(axis=-1)
    b=base.cumsum(axis=-1)
    d=np.log(2.)-np.logaddexp(-s,-b)
    peak=float(np.maximum(d-b,d-s).max())
    check(peak<=np.log(2.)+1e-10,'prefix regret')
    return np.diff(d,axis=-1,prepend=0.),peak


def trajectory(prior,ev):
    # Two leading models = measured physical logits and direct semantic formula.
    # Only current target entries need evaluating because all divisors are known.
    shape=prior.shape+(4,)
    a=np.broadcast_to(prior[...,None],shape).copy()
    for k,gain in enumerate(STRENGTH):
        counts=ev[:,:,k,:,:].astype('d')
        local,good,bad=(counts[:,:,j,:] for j in range(3))
        mass=np.stack([good,bad,np.zeros_like(good),good/FACTOR[k]],axis=-2)+local[:,:,None,:]
        a=(a*gain+mass[None,:,:,:,1])/(gain+mass[None,:,:,:,0])
    check(np.all((a>0)&(a<=1.)),'law')
    l=-np.log(a)
    correct,wrong,absent,unit=(l[...,j] for j in range(4))
    c,peak=mixed(correct,absent)
    w,other=mixed(wrong,absent)
    return np.stack([c,w,absent,unit,-np.log(prior),correct,wrong],axis=-1),max(peak,other)


def predict(table,ctx,prefix,*,unit=False):
    """Full distribution equivalent to the lazy scorer for an ordinary query."""
    check(len(ctx)>0,'context')
    a=table.copy()
    for k in range(1,min(5,len(ctx))+1):
        key=ctx[-k:]
        counts=np.zeros(256,'d')
        for j in range(k,len(ctx)):
            if ctx[j-k:j]==key:counts[ctx[j]]+=1.
        if prefix is not None and key in prefix.index:
            counts+=prefix.w[prefix.index[key]]/(FACTOR[k-1] if unit else 1.)
        a=(a*STRENGTH[k-1]+counts)/(STRENGTH[k-1]+counts.sum())
    check(np.all(a>0) and abs(a.sum()-1.)<1e-10,'normalization')
    return a
