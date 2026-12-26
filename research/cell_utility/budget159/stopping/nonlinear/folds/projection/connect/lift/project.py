"""One conditional affine subspace replacement followed by a common vocabulary offset."""
import numpy as np


def matrix(table,ids,direction):
    v = table[ids]
    right = np.linalg.pinv(v)
    if np.max(np.abs(v@right-np.eye(len(v))))>=1.e-10:
        raise ValueError("unreachable scores")
    a = table@direction
    gap = np.min(a[ids])-np.max(np.delete(a,ids))
    if gap<=0 or np.max(abs(a[ids]-1))>=1.e-10:
        raise ValueError("not a common action separator")
    return (v,right,direction,np.linalg.norm(table,axis=1).max(),gap)


def run(h,s,params,enable):
    if type(enable) is not bool:
        raise ValueError("trusted boolean event required")
    if not enable:
        return h.copy(),h.copy()
    a,p,u,norm,gap = params
    if h.shape!=(len(s),len(u)) or s.shape[1]!=len(a) or s.dtype!=h.dtype:
        raise ValueError("unaligned event")
    v = h+(s-h@a.T)@p.T
    amp = (1+np.max(np.abs(s),axis=1)+norm*np.linalg.norm(v,axis=1))/gap
    z = v+amp[:,None]*u
    if not np.isfinite(z).all():
        raise ValueError("invalid projection")
    return v,z


def logits(h,table):
    return (h/np.sqrt((h*h).mean(axis=1,keepdims=True)+1.e-5))@table.T
