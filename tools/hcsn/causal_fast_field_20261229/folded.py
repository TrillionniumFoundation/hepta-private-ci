"""Exploit exact evenness and half-period antisymmetry of the stored FP32 table.

Use the original stem and operators as the comparison, never cache predictions.
"""
from collections import defaultdict
import numpy as np
from structured import check, Structured


class Signed:
    """Sparse gather, or its transpose, with optional signed folding."""
    def __init__(self,idx,addr,length,sign=None):
        self.index,self.address = idx,addr
        self.sign = sign
        self.length = length
        order = np.argsort(addr,kind="stable")
        self.read = idx[order]
        self.weight = None if sign is None else sign[order]
        self.where,self.starts = np.unique(addr[order],return_index=True)
        self.identity = np.array_equal(np.arange(length),self.where)
        self.injective = len(self.where)==len(addr)

    def gather(self,x):
        data = x[:,self.read]
        if self.weight is not None:
            data = data*self.weight
        if not self.injective:
            data = np.add.reduceat(data,self.starts,axis=1)
        if self.identity:
            return data
        u = np.zeros((len(x),self.length))
        u[:,self.where] = data
        return u

    def lift(self,u):
        x = u[:,self.address]
        return x if self.sign is None else x*self.sign


def representatives(n):
    """One residue per orbit {u,-u,u+n/2,-u+n/2}, n=2^m or 5*2^m, m>=3."""
    z = n//5 if n%5==0 else n
    check(z>=8 and not z&(z-1),"unsupported")
    a = np.array([pow(5,k,z) for k in range(z//8)],dtype="i8")
    if z!=n:
        residue = np.array([1,2,4,3],dtype="i8")[:,None]
        a = a+z*((residue-a)*pow(z,-1,5)%5)
    return a


def even_index(n,ids):
    # Only u and -u are identified. Half-period partners need separate slots.
    paired = np.r_[ids.ravel(),ids.ravel()+n//2]%n
    full = np.r_[paired,-paired]%n
    check(len(np.unique(full))==len(full) and np.all(np.gcd(full,n)==1),"overlap")
    index = np.full(n,-1,dtype=np.int64)
    index[paired] = index[(-paired)%n] = np.arange(len(paired))
    return index


class Fold:
    """One signed circular correlation, packed as half as many complex numbers."""
    def __init__(self,book,n,mult,idx,cols):
        self.n = n
        ids = representatives(n)
        self.dim,self.q = ids.size,ids.shape[-1]
        self.shape = ids.shape
        index = even_index(n,ids)
        j = index[cols%n]
        check(j.min()>=0,"column address")
        self.src = Signed(idx,j%self.dim,self.dim,np.where(j>=self.dim,-1.,1.))
        self.twist = np.exp(1j*np.pi*np.arange(self.q//2)/self.q)
        self.axes = (-1,) if ids.ndim==1 else (-2,-1)
        h = book[mult*ids].astype("d")[None]
        self.spec = self.forward(h)

    def forward(self,u):
        if self.q>1:
            h = self.q//2
            u = (u[...,:h]+1j*u[...,h:])*self.twist
        return np.fft.fftn(u,axes=self.axes)

    def apply(self,u):
        z = self.forward(u.reshape((len(u),)+self.shape))
        y = np.fft.ifftn(z.conj()*self.spec,axes=self.axes)
        if self.q>1:
            y *= self.twist.conj()
            y = np.concatenate((y.real,y.imag),axis=-1)
        else:
            y = y.real
        return y.reshape(len(u),-1)


class Chain:
    """Halving the modulus splits symmetric and antisymmetric components."""
    def __init__(self,idx,rows,levels):
        self.levels = sorted(levels,key=lambda x:-x.n)
        root = self.levels[0]
        inv = even_index(root.n,representatives(root.n))
        addr = inv[rows%root.n]
        check(addr.min()>=0,"row address")
        self.dst = Signed(idx,addr,2*root.dim)
        self.link = []
        for large,small in zip(self.levels,self.levels[1:]):
            n = small.n
            check(large.n==n*2,"nonadjacent")
            inv = even_index(n,representatives(n))
            address = inv[representatives(large.n).ravel()%n]
            check(np.array_equal(np.sort(address),np.arange(2*small.dim)),"not permutation")
            self.link.append((address,np.argsort(address)))

    def apply(self,x,y,transpose):
        if transpose:
            data = self.dst.gather(x)
            for i,level in enumerate(self.levels):
                a,b = data[:,:level.dim],data[:,level.dim:]
                y[:,level.src.index] += level.src.lift(level.apply(a-b))
                if i<len(self.link):
                    data = (a+b)[:,self.link[i][1]]
        else:
            data = None
            for i in range(len(self.levels)-1,-1,-1):
                level = self.levels[i]
                u = level.apply(level.src.gather(x))
                if data is None:
                    data = np.concatenate((u,-u),axis=1)
                else:
                    shared = data[:,self.link[i][0]]
                    data = np.concatenate((shared+u,shared-u),axis=1)
            y[:,self.dst.index] += self.dst.lift(data)


def arrays(obj):
    if isinstance(obj,np.ndarray):
        return obj.nbytes
    if isinstance(obj,(tuple,list)):
        return sum(arrays(a) for a in obj)
    if hasattr(obj,"__dict__"):
        return arrays(list(vars(obj).values()))
    return 0


class Folded:
    def __init__(self,book,d):
        M = 4*d
        w = book[:-1]
        check(w.shape==(M,) and np.array_equal(w[1:],w[:0:-1])
              and np.array_equal(w[:2*d],-w[2*d:]),"book symmetry required")
        self.dc = float(book[-1])
        self.chains,self.small = [],[]
        self.positions = self.folds = self.entries = 0
        rows,cols = 2*np.arange(d)+1,np.arange(1,d)
        for a0 in np.unique(np.gcd(rows,M)):
            a = int(a0)
            sub = M//a
            row_idx = np.flatnonzero(np.gcd(rows,M)==a)
            factors = np.gcd(cols,sub)
            levels = defaultdict(list)
            for b0 in np.unique(factors):
                b = int(b0)
                n = sub//b
                col_idx = cols[factors==b]
                if n%8:
                    check(n<=20 and len(col_idx)<=16,"too many exceptional columns")
                    ix = (rows[row_idx,None]*col_idx)%M
                    self.small.append((row_idx,col_idx,book[ix].astype("d")))
                    self.entries += ix.size
                    continue
                f = Fold(book,n,a*b,col_idx,col_idx//b)
                levels[n%5==0].append(f)
                self.folds += 1
                self.positions += f.dim
            for group in levels.values():
                self.chains.append(Chain(row_idx,rows[row_idx]//a,group))
        self.bytes = arrays(self)+8

    def apply(self,x,transpose):
        x = x.astype("d",copy=False)
        y = np.zeros_like(x)
        if transpose:
            y[:,0] = x.sum(axis=1)*self.dc
        else:
            y[:] = x[:,:1]*self.dc
        for chain in self.chains:
            chain.apply(x,y,transpose)
        for i,j,m in self.small:
            if transpose:
                y[:,j] += x[:,i]@m
            else:
                y[:,i] += x[:,j]@m.T
        return y


class FastFolded(Structured):
    """Assemble from an existing shared-book plan and replace the operator."""
    def __init__(self,source):
        super().__init__(source,"table")
        old = self.op
        self.op = Folded(self.book,self.d)
        for product in self.products:
            product.T.op = self.op
        self.array_bytes += self.op.bytes-old.bytes
