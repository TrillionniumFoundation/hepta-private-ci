"""A conditional block completion from source-local sparse messages."""
import numpy as np
import scipy.linalg as la
import scipy.sparse as sp

from talk_compact import encode
from talk_data import need
from talk_topology import decode, entries


def labels(group):
    return np.r_[group,np.zeros(7,dtype=int)]


def upload(x,y,active,group):
    # The intercept row of the Gram is redundant, since each target is one-hot.
    ids = encode(active,y)
    need(x.shape==(len(y),len(group)+8) and np.all(x[:,-1].toarray()==1))
    targets = sp.csr_matrix((np.ones(len(y)),(np.arange(len(y)),ids)),shape=(len(y),len(active)))
    b = (x.T@targets).tocoo()
    b.eliminate_zeros()
    cross = entries(b.row,b.col,b.data)
    z = x[:,:-1]
    q = sp.triu(z.T@z,format="coo")
    q.eliminate_zeros()
    gids = labels(group)
    l,r = gids[q.row],gids[q.col]
    keep = (l==0)|(r==0)|(l==r)
    gram = entries(q.row[keep],q.col[keep],q.data[keep])
    return (gram,cross),12*q.nnz+len(cross)


class Blocks:
    """Center by all, plus separate leaves. Never allocate a global square matrix."""
    def __init__(self,group,nclass):
        self.groups = flags = labels(group)
        n = len(flags)
        need(0<n<65536 and 0<nclass<65536 and np.all(flags>=0))
        unique = np.unique(flags)
        need(np.array_equal(unique,np.arange(len(unique))))
        self.center = c = np.flatnonzero(flags==0)
        self.index = idx = [np.flatnonzero(flags==i) for i in unique[1:]]
        self.rhs = np.zeros((n+1,nclass))
        self.common = np.zeros((len(c),n))
        self.pos = np.empty(n,dtype=np.int64)
        self.width = np.zeros(n,dtype=np.int64)
        self.offset = np.zeros(n,dtype=np.int64)
        self.pos[c] = np.arange(len(c))
        total = 0
        self.local = []
        for p in idx:
            self.pos[p] = np.arange(len(p))
            self.width[p] = len(p)
            self.offset[p] = total
            total += len(p)**2
        self.tail = np.zeros(total)
        for p in idx:
            start = self.offset[p[0]]
            self.local.append(self.tail[start:start+len(p)**2].reshape(len(p),len(p)))

    def receive(self,pair):
        n,c = self.rhs.shape
        r,s,b = decode(pair[1],n,c)
        i,j,v = decode(pair[0],n-1,n-1)
        g = self.groups
        need(np.all(i<=j) and np.all((g[i]==g[j])|(g[i]==0)|(g[j]==0)))
        # Sender indices refer to the original feature space.
        np.add.at(self.rhs,(r,s),b)
        for p,q,use in ((i,j,g[i]==0),(j,i,(g[j]==0)&(i!=j))):
            np.add.at(self.common,(self.pos[p[use]],q[use]),v[use])
        use = (g[i]>0)&(g[j]>0)
        for p,q,ix in ((i,j,use),(j,i,use&(i!=j))):
            a,d = p[ix],q[ix]
            key = self.offset[a]+self.pos[a]*self.width[a]+self.pos[d]
            np.add.at(self.tail,key,v[ix])

    def chunks(self,penalty):
        need(penalty>0 and np.isfinite(penalty))
        count = self.rhs[-1].sum()
        need(count>0)
        mean = self.rhs[:-1].sum(axis=1)/count
        c = self.center
        a = self.common-np.outer(mean[c],mean)*count
        a[np.arange(len(c)),c] += penalty
        b = self.rhs[:-1]-np.outer(mean,self.rhs[-1])
        def leaves():
            for p,m in zip(self.index,self.local):
                d = m-count*np.outer(mean[p],mean[p])
                d.flat[::len(d)+1] += penalty
                yield p,d
        return a,b,mean,self.rhs[-1]/count,leaves()

    def solve(self,penalty):
        a,b,mean,prior,leaves = self.chunks(penalty)
        c = self.center
        base = la.cho_factor(a[:,c],lower=True)
        center = la.cho_solve(base,b[c])
        w = np.zeros_like(self.rhs)
        w[c] = center
        for p,d in leaves:
            cross = a[:,p]
            direction = la.cho_solve(base,cross)
            schur = d-cross.T@direction
            w[p] = la.cho_solve(la.cho_factor(schur,lower=True),b[p]-cross.T@center)
            w[c] -= direction@w[p]
        w[-1] = prior-mean@w[:-1]
        need(np.isfinite(w).all())
        return w

    def check(self,g,b):
        # Used in the evaluation harness only, with the dense reference.
        need(np.array_equal(b,self.rhs))
        need(np.array_equal(self.common,g[self.center,:-1]))
        for p,d in zip(self.index,self.local):
            need(np.array_equal(d,g[np.ix_(p,p)]))
        need(np.array_equal(b.sum(axis=1),g[:,-1]))
