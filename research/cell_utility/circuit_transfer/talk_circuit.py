"""Source-local operator products and error estimates for a centered ridge head."""
from time import process_time_ns

import numpy as np
import scipy.linalg as la
import scipy.sparse as sparse

from talk_compact import encode
from talk_data import need
from talk_words import segments

STEPS = (1,2,4,8,16,32,64)
METHODS = ("none","diagonal","blocks")


class Local:
    """Simulated worker with no other source's rows."""
    def __init__(self,x,y,active):
        self.x = x[:,:-1].tocsr()
        self.width = self.x.shape[1]
        self.ids = np.unique(self.x.indices)
        self.labels = encode(active,y)
        self.count = len(active)

    def initial(self):
        y = sparse.csr_matrix((np.ones(len(self.labels)),(np.arange(len(self.labels)),self.labels)),
                              shape=(len(self.labels),self.count))
        b = (self.x.T@y).toarray()
        local = []
        for part in segments(self.width+1):
            X = self.x[:,part]
            local.append((X.T@X).toarray())
        return b,np.bincount(self.labels,minlength=self.count),local

    def multiply(self,w):
        return self.x.T@(self.x@w)

    def wire(self):
        # Audit only. Full matrices are never needed by the iterative solve.
        b,counts,local = self.initial()
        rhs = int(np.count_nonzero(b)+np.count_nonzero(counts))
        block = sum(np.count_nonzero(np.triu(g)) for g in local)
        g = self.x.T@self.x
        g.eliminate_zeros()
        full = sparse.triu(g).nnz
        occupied = len(self.ids)
        return dict(cross=rhs,block=int(block),full=int(full),rows=occupied,
                    raw_direction=2*self.width*self.count*8,
                    compact_direction=2*occupied*self.count*8,indices=2*occupied)


class Circuit:
    def __init__(self,sources,penalty):
        self.sources = sources
        self.lam = penalty
        need(penalty>0 and sources)
        d,c = sources[0].width,sources[0].count
        self.parts = segments(d+1)
        self.grams = [np.zeros((s.stop-s.start,)*2) for s in self.parts]
        cross = np.zeros((d,c))
        n = np.zeros(c,dtype=np.int64)
        for src in sources:
            b,counts,grams = src.initial()
            cross += b
            n += counts
            for g,h in zip(self.grams,grams,strict=True):
                g += h
        self.n = int(n.sum())
        self.mean = cross.sum(axis=1)/self.n
        self.prior = n/self.n
        self.b = cross-np.outer(self.mean,n)
        for s,g in zip(self.parts,self.grams):
            g -= self.n*np.outer(self.mean[s],self.mean[s])
            g.flat[::len(g)+1] += penalty

    def preconditioner(self,kind):
        need(kind in METHODS)
        if kind=="none":
            return lambda r:r.copy()
        if kind=="diagonal":
            diagonal = np.concatenate([g.diagonal() for g in self.grams])
            return lambda r:r/diagonal[:,None]
        factors = [la.cho_factor(g,lower=True) for g in self.grams]
        def apply(r):
            z = np.empty_like(r)
            for part,factor in zip(self.parts,factors):
                z[part] = la.cho_solve(factor,r[part],check_finite=False)
            return z
        return apply

    def mul(self,w):
        value = self.lam*w
        for worker in self.sources:
            value += worker.multiply(w)
        return value-self.n*np.outer(self.mean,self.mean@w)

    def restore(self,w):
        return np.vstack((w,self.prior-self.mean@w))

    def solve(self,method,steps=STEPS):
        """One independent direction per output column, sharing source passes."""
        need(tuple(sorted(set(steps)))==steps and steps[0]>0)
        start = process_time_ns()
        op = self.preconditioner(method)
        w = np.zeros_like(self.b)
        r = self.b.copy()
        p = op(r)
        rho = (r*p).sum(axis=0)
        first = rho.copy()
        cost = 0
        for i in range(1,max(steps)+1):
            active = rho > first*1e-28
            p[:,~active] = 0
            a = self.mul(p)
            top = (p*a).sum(axis=0)
            need(np.all(top[active]>0))
            scale = np.divide(rho,top,out=np.zeros_like(top),where=active)
            w += p*scale
            r -= a*scale
            z = op(r)
            next_rho = (r*z).sum(axis=0)
            need(np.all(next_rho>=0))
            p = z+p*np.divide(next_rho,rho,out=np.zeros_like(rho),where=active)
            rho = np.where(active,next_rho,0)
            if i in steps:
                cost += process_time_ns()-start
                yield i,w.copy(),cost
                start = process_time_ns()

    def count(self):
        ws = [p.wire() for p in self.sources]
        sums = {k:sum(v[k] for v in ws) for k in ws[0]}
        d,c = self.b.shape
        # Triangular coordinates for the Gram, rectangular for RHS incl. intercept.
        shape = dict(full=d*(d+1)//2,block=sum(len(v)*(len(v)+1)//2 for v in self.grams),
                     rhs=(d+1)*c)
        dense,compressed = {},{}
        for k in ("block","full"):
            dense[k] = len(ws)*8*(shape[k]+shape["rhs"])
            compressed[k] = 12*(sums[k]+sums["cross"])
        return dict(sources=len(ws),transfer=sums,shape=shape,dense=dense,coo=compressed)


def radius(z,mean):
    x = z[:,:-1]
    squared = x.multiply(x).sum(axis=1).A1-2*(x@mean)+mean@mean
    return np.sqrt(np.maximum(0,squared))


def certify(scores,sensitivity,expected):
    best = scores.argmax(axis=1)
    other = scores+sensitivity
    ix = (np.arange(len(best)),best)
    other[ix] = -np.inf
    guaranteed = (scores-sensitivity)[ix] > other.max(axis=1)
    fail = best!=expected
    return dict(different=int(fail.sum()),accepted=int(guaranteed.sum()),
                false=int(np.sum(guaranteed & fail)))
