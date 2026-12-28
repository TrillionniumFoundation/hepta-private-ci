"""Causal mixtures over versioned, removable Cells with integer sufficient statistics."""
import numpy as np

from suffix_inputs import LANG, check, sha
from suffix_train import EOS, RADIX, ORDER, MASK, pack
from suffix_merge import merge


class Model:
    def __init__(self,counts):
        keys = np.fromiter(counts,dtype=np.int64,count=len(counts))
        values = np.fromiter(counts.values(),dtype=np.int64,count=len(counts))
        self.keys,loc = np.unique(keys>>5,return_inverse=True)
        check(len(self.keys)>0 and self.keys[0]==1 and min(values)>0,"empty cell")
        self.freq = np.zeros((len(self.keys),RADIX),dtype=np.int64)
        self.freq[loc,keys & 31] = values
        self.den = self.freq.sum(axis=1)+8

    def predict(self,h,length,low=False):
        n = len(h)
        p = np.broadcast_to((self.freq[0]+8/RADIX)/self.den[0],(n,RADIX)).copy()
        for k in range(1,min(length,ORDER)+1):
            mark = 1<<(5*k)
            needle = mark | (h & (mark-1))
            index = np.minimum(self.keys.searchsorted(needle),len(self.keys)-1)
            pos, = np.where(self.keys[index]==needle)
            j = index[pos]
            p[pos] = (self.freq[j]+8*p[pos])/self.den[j,None]
            if k==2 and low:
                shallow = p.copy()
        if low:
            return p,shallow if length>=2 else p.copy()
        return p


def advance(h,y):
    return ((h<<5)|y)&MASK


def posterior(w,p,y):
    joint = w*p[np.arange(len(w)),:,y]
    norm = joint.sum(axis=1)
    check(np.all(norm>0),"zero likelihood")
    return joint/norm[:,None],norm


class Circuit:
    def __init__(self,sources):
        check(tuple(sources)==LANG,"source basis")
        self._sources = dict(sources)
        self._models = {l:Model(c) for l,c in sources.items()}
        self._pool = merge(sources.values())
        self._generation = 1
        self._pooled = Model(self._pool)

    def version(self):
        return self._generation

    def _require(self,v):
        check(v==self._generation and self._models,"stale or empty")

    def predict(self,v,h,length):
        self._require(v)
        return np.stack([m.predict(h,length) for m in self._models.values()],axis=1)

    def pooled(self,v,h,length):
        self._require(v)
        return self._pooled.predict(h,length,True)

    def withdraw(self,v,name):
        self._require(v)
        check(name in self._sources,"absent")
        removed = self._sources[name]
        self._pool.subtract(removed)
        check(min(self._pool.values())>=0,"negative counts")
        self._pool = +self._pool
        del self._models[name]
        del self._sources[name]
        self._pooled = Model(self._pool) if self._sources else None
        self._generation += 1
        return self.version()

    def state(self,v):
        check(v==self.version(),"stale")
        return pack(self._pool)

    def prior(self,v,n):
        self._require(v)
        k = len(self._models)
        return np.full((n,k),1/k)

    def start(self,v,x):
        h = np.zeros(len(x),np.int64)
        w = self.prior(v,len(h))
        for j,y in enumerate(x.T):
            w,_ = posterior(w,self.predict(v,h,j),y)
            h = advance(h,y)
        return h,w


def must_reject(f):
    try:
        f()
    except ValueError:
        return
    raise AssertionError("expected rejection")


def withdrawals(sources,x):
    tested = {}
    for drop in LANG:
        net = Circuit(sources)
        original = net.version()
        h,w = net.start(original,x)
        v = net.withdraw(original,drop)
        must_reject(lambda:net.predict(original,h,8))
        must_reject(lambda:net.pooled(original,h,8))
        must_reject(lambda:net.withdraw(v,drop))
        retained = {l:c for l,c in sources.items() if l!=drop}
        raw = net.state(v)
        check(raw==pack(merge(retained.values())),"withdraw counts")
        keep = [i for i,l in enumerate(LANG) if l!=drop]
        h2,w2 = net.start(v,x)
        target = w[:,keep]/w[:,keep].sum(axis=1)[:,None]
        diff = float(np.max(abs(w2-target)))
        check(np.array_equal(h,h2) and diff<1e-13,"posterior renormalization")
        p = net.predict(v,h2,8)
        chosen = (p*w2[:,:,None]).sum(axis=1).argmax(axis=1)
        tested[drop] = dict(state=sha(raw),max_prior_error=diff,
                            actions=sha(chosen.astype(np.uint8).tobytes()))
        for name in retained:
            v = net.withdraw(v,name)
        check(not net.state(v).strip(b"\x00"),"zero state")
        must_reject(lambda:net.start(v,x))
        must_reject(lambda:net.pooled(v,h,8))
        must_reject(lambda:net.predict(v,h,8))
    return tested
