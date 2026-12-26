"""A causal readout over a fixed feature map. Keep contributions local to this experiment."""
from hashlib import sha256
import numpy as np

from open_decoder import body,require
from open_tasks import LETTERS,normalized


def targets(letters):
    require(type(letters) is str and all(c in LETTERS[:4] for c in letters),"closed alphabet")
    return np.array([int(c in letters) for c in LETTERS[:4]],np.float64)


def select(z):
    require(z.shape==(4,) and np.isfinite(z).all(),"scores")
    return "".join(c for c,v in zip(LETTERS[:4],z) if np.rint(v*2**24)>=2**23)


def direct(z,y,query):
    if not len(z):
        return np.zeros((len(query),4))
    return (query@z.T)@np.linalg.solve(z@z.T+4*np.eye(len(z)),y)


class PrefixHead:
    def __init__(self,width,capacity):
        self.x = np.zeros((capacity,width))
        self.y = np.zeros((capacity,4))
        self.inv = np.zeros((capacity,capacity))
        self.n = 0

    def score(self,x):
        n = self.n
        return (x@self.x[:n].T)@(self.inv[:n,:n]@self.y[:n])

    def add(self,r,y):
        n = self.n
        require(n<len(self.x) and r.shape==self.x[0].shape and np.isfinite(r).all(),"capacity")
        require(y.shape==(4,) and ((y==0)|(y==1)).all(),"label")
        col = self.x[:n]@r
        z = self.inv[:n,:n]@col
        gap = float(4+r@r-col@z)
        require(gap>=4-1e-9,"Schur margin")
        self.inv[:n,:n] += np.outer(z,z)/gap
        self.inv[:n,n] = self.inv[n,:n] = -z/gap
        self.inv[n,n] = 1/gap
        self.x[n] = r
        self.y[n] = y
        self.n += 1

    def remove(self,j):
        require(type(j) is int and 0<=j<self.n,"membership")
        keep = [i for i in range(self.n) if i!=j]
        col = self.inv[keep,j]
        reduced = self.inv[np.ix_(keep,keep)]-np.outer(col,col)/self.inv[j,j]
        self.n -= 1
        self.x[:self.n] = self.x[keep]
        self.y[:self.n] = self.y[keep]
        self.inv[:self.n,:self.n] = reduced
        self.x[self.n].fill(0)
        self.y[self.n].fill(0)
        self.inv[self.n,:].fill(0)
        self.inv[:,self.n].fill(0)


class Observer:
    """Separate models and accepted histories for each teacher decoding condition."""
    def __init__(self,mode):
        self.mode = mode
        self.heads = {}
        self.trace = sha256()
        self.inflight = None
        self.done = 0

    def start(self,i,parsed,hidden):
        require(i==self.done and self.inflight is None,"arrival")
        record = []
        for key,x in (("text",parsed),("latent",normalized(hidden[None,:])[0])):
            if key not in self.heads:
                self.heads[key] = PrefixHead(len(x),64)
            head = self.heads[key]
            record.append((key,x.copy(),head.n,select(head.score(x))))
        self.inflight = record
        return [p[-1] for p in record]

    def complete(self,i,split,actual,passed):
        require(i==self.done and self.inflight is not None and type(passed) is bool,"completion")
        require((split=="train")==(i<64),"split")
        item = []
        for key,x,n,pred in self.inflight:
            h = self.heads[key]
            require(n==h.n,"frozen step")
            if passed and split=="train":
                h.add(x,targets(actual))
            item.append([key,n,pred,h.n])
        self.trace.update(body([i,self.mode,item]))
        self.done += 1
        self.inflight = None

    def digest(self):
        require(self.inflight is None and self.done==142,"incomplete")
        return self.trace.hexdigest()


def audit_stream(mode,items,text,hidden,rows):
    obj = Observer(mode)
    matches = {k:0 for k in ("text","latent")}
    labels,accepted = [],[]
    max_err = 0.
    latent = normalized(hidden)
    for i,((split,_,goal),(used,end,passed,_)) in enumerate(zip(items,rows,strict=True)):
        require(passed==(sorted(used)==list(goal) and end=="finish"),"admission")
        decisions = obj.start(i,text[i],hidden[i])
        for (key,x),chosen in zip((("text",text),("latent",latent)),decisions):
            before = obj.heads[key].score(x[i])
            gold = direct(x[accepted],np.asarray(labels),x[i:i+1])[0]
            require(select(gold)==chosen and np.max(np.abs(before-gold))<1e-8,"prequential replay")
            max_err = max(max_err,float(np.max(np.abs(before-gold))))
            if split=="train":
                matches[key] += int(chosen==goal)
        obj.complete(i,split,used,passed)
        if passed and split=="train":
            accepted.append(i)
            labels.append(targets(used))
    return dict(accepted=len(accepted),pre=matches,error=max_err,trace=obj.digest())
