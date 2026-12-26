"""Envelope of affine vocabulary constraints in one scalar. No Torch dependency."""
import numpy as np


def augmented(raw,eps):
    a = np.asarray(raw,dtype=np.float64)
    if a.ndim!=2 or not np.isfinite(a).all() or eps<0:
        raise ValueError("invalid terminal states")
    return np.column_stack((a-a.mean(1,keepdims=True),np.full(len(a),np.sqrt(a.shape[1]*eps))))


class Table:
    def __init__(self,matrix,gain,bias,eps,cols,tokens,margin=1.001):
        n,d = matrix.shape
        keys = np.asarray(tokens,dtype=int)
        if (d<2 or n<2 or eps<=0 or cols.shape!=(len(keys),d) or
                np.any(keys<0) or np.any(keys>=n) or margin<=0):
            raise ValueError("invalid enrollment")
        self.keys = keys.copy()
        self.delta = augmented(cols,0.)
        self.eps = float(eps)
        self.size = np.linalg.norm(self.delta,axis=1)
        self.bias = matrix.astype(float)@bias
        r = (self.delta[:,:-1]*gain*np.sqrt(d))@matrix.astype(float).T
        u = np.arange(len(keys)),keys
        b = (margin-self.bias[keys])[:,None]+self.bias
        v = r[u][:,None]-r-self.size[:,None]*b
        v[u],b[u] = 1.,0.
        self.valid = np.isfinite(v).all(1)&(v.min(1)>0)&(self.size>0)
        v[~self.valid] = 1.
        self.inverse = 1./v
        self.slope = b*self.inverse
        self.inverse[u] = 0.
        self.bytes = sum(t.nbytes for t in vars(self).values() if isinstance(t,np.ndarray))

    def bounds(self,residual,logits,index,rounds):
        """Return the enclosing lower bound, feasible upper estimate and validity flag."""
        if type(rounds) is not int or rounds<0:
            raise ValueError("round count")
        x = augmented(residual,self.eps)
        a = np.linalg.norm(x,axis=1)
        d,s = self.delta[index],self.size[index]
        left = (x*d).sum(1)/np.where(s>0,s,1.)
        right = a
        q = logits-self.bias
        u = np.arange(len(q)),self.keys[index]
        offset = (q-q[u][:,None])*a[:,None]*self.inverse[index]
        t = self.slope[index]
        def ends(low,high):
            l,r = offset+t*low[:,None],offset+t*high[:,None]
            return np.minimum(l,r).max(1),np.maximum(l,r).max(1)
        def D(z):
            return np.linalg.norm(x+d*z[:,None],axis=1)-s*z
        lo,hi = ends(left,right)
        for _ in range(rounds):
            l,r = ends(D(hi),D(lo))
            lo,hi = np.maximum(lo,l),np.minimum(hi,r)
        valid = self.valid[index]&np.isfinite(hi)&np.isfinite(lo)&(hi>=lo-1.e-10)&(hi>=0)
        return lo,hi,valid

    def values(self,residual,logits,index,rounds):
        lo,hi,ok = self.bounds(residual,logits,index,rounds)
        hi = np.nextafter(hi.astype(np.float32),np.float32(np.inf))
        hi = np.where(hi==np.nextafter(np.float32(0),np.float32(np.inf)),np.float32(0),hi)
        ok &= np.isfinite(hi)&(hi<=512)
        return np.where(ok,hi,np.float32(0)),ok
