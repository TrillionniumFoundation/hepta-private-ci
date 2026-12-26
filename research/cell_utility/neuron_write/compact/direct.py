"""Stop per target when its observed asymptotic gap is large enough. No query examples."""
import numpy as np

from ..analytic.bound import augmented
from ..separate.choose import line


def affine(matrix,gain,bias):
    w = np.asarray(matrix,dtype=float)
    if w.ndim!=2 or min(w.shape)<2 or gain.shape!=bias.shape or bias.shape!=(w.shape[1],):
        raise ValueError("terminal map")
    a = w*gain
    a -= a.mean(1,keepdims=True)
    a *= np.sqrt(w.shape[1])
    c = w@bias
    if not np.isfinite(a).all() or not np.isfinite(c).all():
        raise ValueError("invalid coefficients")
    return a,c


def directions(a,c,targets,threshold=5.,cap=32):
    keys,expand = np.unique(np.asarray(targets,dtype=np.int64),return_inverse=True)
    if (not len(keys) or keys.min()<0 or keys.max()>=len(a) or not np.isfinite(threshold)
            or type(cap) is not int or not 0<=cap<=32):
        raise ValueError("invalid fit")
    u = a[keys].copy()
    keep = np.zeros_like(u)
    low = np.full(len(keys),-np.inf)
    stage = np.full(len(keys),-1)
    rows = np.arange(len(keys))
    sizes = []
    for k in range(cap+1):
        norm = np.linalg.norm(u,axis=1)
        # A zero dual vector gives no next direction. Keep the best trial, if any.
        active = norm>0
        rows,u = rows[active],u[active]
        if k:
            offset = offset[active]
        if not len(rows):
            break
        sizes.append(len(rows))
        z = u/norm[active,None]
        values = z@a.T
        values += c
        p = np.arange(len(rows))
        t = keys[rows]
        own = values[p,t].copy()
        values[p,t] = -np.inf
        j = values.argmax(1)
        gap = own-values[p,j]
        update = gap>low[rows]
        keep[rows[update]] = z[update]
        stage[rows[update]] = k
        low[rows] = np.maximum(gap,low[rows])
        more = low[rows]<threshold
        if not more.any() or k==cap:
            break
        rows,u,j,t = rows[more],u[more],j[more],t[more]
        new,q = a[t]-a[j],c[t]-c[j]
        if k:
            offset = offset[more]
            step = line(u,new-u,q-offset)
            u += (new-u)*step[:,None]
            offset += (q-offset)*step
        else:
            u,offset = new,q
    info = dict(width=sizes,step=stage[expand].tolist(),targets=len(keys))
    return keep[expand].astype(np.float32),info


class Compact:
    """Exact constraints on a short list plus one upper bound on its complement."""
    def __init__(self,a,c,eps,columns,targets,width=64,margin=1.001):
        n,d = a.shape
        keys = np.asarray(targets,dtype=np.int64)
        if (keys.ndim!=1 or not len(keys) or np.any(keys<0) or np.any(keys>=n) or not np.isfinite(eps) or not eps>0 or
                not np.isfinite(margin) or not margin>0 or type(width) is not int or not 0<=width<=n-2 or
                c.shape!=(n,) or columns.shape!=(len(keys),d)):
            raise ValueError("invalid table")
        self.keys = keys.copy()
        self.vocab = n
        self.eps,self.margin = float(eps),float(margin)
        self.delta = augmented(columns,0.)
        self.size = np.linalg.norm(self.delta,axis=1)
        r = self.delta[:,:-1]@a.T
        p = np.arange(len(keys))
        b = margin-c[keys,None]+c
        v = r[p,keys,None]-r-self.size[:,None]*b
        v[p,keys] = np.inf
        self.valid = (v.min(1)>0)&(self.size>0)&np.isfinite(b).all(1)
        # Use sorted indices for deterministic summand order. Ties at the cut need not be unique.
        ix = np.argpartition(v,width,axis=1)[:,:width]
        self.items = np.sort(ix,axis=1)
        where = p[:,None],self.items
        self.b = b[where]
        self.v = v[where]
        v[where] = np.inf
        b[where] = np.inf
        b[p,keys] = np.inf
        self.floor = v.min(1)
        self.bias_floor = b.min(1)
        self.valid &= np.isfinite(self.floor)&np.isfinite(self.bias_floor)
        self.floor[~self.valid] = 1.
        self.v[~self.valid] = 1.
        self.bytes = sum(arr.nbytes for arr in vars(self).values() if isinstance(arr,np.ndarray))

    def values(self,residual,logits,index):
        x = augmented(residual,self.eps)
        ids = np.asarray(index)
        if (ids.shape!=(len(x),) or np.any(ids<0) or np.any(ids>=len(self.keys)) or
                logits.shape!=(len(x),self.vocab) or not np.isfinite(logits).all()):
            raise ValueError("invalid query")
        length = np.linalg.norm(x,axis=1)
        s = self.size[ids]
        projection = np.minimum(length,(x*self.delta[ids]).sum(1)/np.where(s>0,s,1.))
        spread = length-projection
        rows = np.arange(len(x))
        base = self.margin-logits[rows,self.keys[ids]].astype(float)
        # Including the target and shortlist in the maximum only enlarges the complement bound.
        high = (length*(logits.max(1)+base)-spread*np.minimum(0.,self.bias_floor[ids]))/self.floor[ids]
        if self.items.shape[1]:
            z = logits[rows[:,None],self.items[ids]]
            bound = length[:,None]*(z+base[:,None])-spread[:,None]*np.minimum(0.,self.b[ids])
            high = np.maximum(high,(bound/self.v[ids]).max(1))
        scale = np.nextafter(np.maximum(0.,high).astype(np.float32),np.float32(np.inf))
        ok = self.valid[ids]&np.isfinite(scale)&(scale<=512)
        return np.where(ok,scale,np.float32(0)),ok
