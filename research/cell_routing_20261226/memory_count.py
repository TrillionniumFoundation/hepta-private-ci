"""Request-scoped interpolated suffix counts. Never observe a future target."""
import numpy as np


def check(ok,label):
    if not ok:
        raise ValueError(label)


LEVELS = 5
ALPHAS = (4,16,64,256)
MIX = (0.,1/64,1/16,1/4,1/2,1.)


def update(table,context,x):
    entry = table.setdefault(context,{})
    entry[-1] = entry.get(-1,0)+1
    entry[x] = entry.get(x,0)+1


def adapt(entry,x,p,alpha):
    if entry:
        return (entry.get(x,0)+alpha*p)/(entry[-1]+alpha)
    return p


class Table:
    def __init__(self,chapters,bigram):
        check(bigram.shape==(256,256) and np.min(bigram)>0 and
              np.max(abs(bigram.sum(1)-1))<1.e-12,"bigram")
        self.first = bigram
        self.global_table = {}
        for s in chapters:
            for t,x in enumerate(s):
                for j in range(2,min(t,LEVELS)+1):
                    update(self.global_table,s[t-j:t],x)

    def probabilities(self,s,alpha,clear=0):
        # clear is the boundary of the portion omitted from request counts.
        # Contexts crossing the boundary include excluded bytes, so they may
        # influence the current prediction but must not be retained in counts.
        check(isinstance(s,bytes) and len(s)>=2 and 0<=clear<len(s) and alpha>0,"sequence")
        local = {}
        for t in range(1,len(s)):
            x = s[t]
            keys = [s[t-j:t] for j in range(1,min(t,LEVELS)+1)]
            p = self.first[s[t-1],x]
            for k in keys[1:]:
                p = adapt(self.global_table.get(k),x,p,8)
            q = p
            for k in keys:
                q = adapt(local.get(k),x,q,alpha)
            yield p,q
            for k in keys:
                if t-len(k)>=clear:
                    update(local,k,x)

    def block(self,s,alpha,clear=0):
        a = np.asarray(list(self.probabilities(s,alpha,clear)),dtype=np.float64)
        check(a.shape==(len(s)-1,2) and np.all((a>0)&(a<=1)),"probabilities")
        return a


def score(prob):
    check(np.all((prob>0)&(prob<=1)),"loss")
    return float(-np.log(prob).mean())


def fused(p,q,b):
    return (1-b)*p+b*q
