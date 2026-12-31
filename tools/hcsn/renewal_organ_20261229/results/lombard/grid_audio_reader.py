"""Fixed pooled-spectrum reader for the waveform round trip. Development voices only.
No synthesized voice is read by construct()."""
import numpy as np
from grid_sound import sound
def pool(A):
    q=np.cos((np.arange(12)+.5)[None,:]*np.pi*np.arange(5)[:,None]/12)
    return (q@A).reshape(len(A),-1)
def construct(A,Y):
    # Within-class covariance with a fixed diagonal reserve. Explicit affine coefficients.
    x=pool(A).astype(float)
    m=x.mean(0);s=np.maximum(x.std(0),.05)
    z=(x-m)/s
    v=np.stack([z[Y==j].mean(0)for j in range(4)])
    e=z-v[Y]
    c=e.T@e/len(x)+.4*np.eye(z.shape[1])
    w=np.linalg.solve(c,v.T)
    b=-.5*np.sum(v.T*w,axis=0)-m@(w/s[:,None])
    return np.vstack((w/s[:,None],b)).T.astype('<f4')
def scores(w,A):
    return pool(A)@w[:,:-1].T+w[:,-1]
def consume(w,sample):
    x=np.array(sample,dtype=float)
    a=sound(x,0.,len(x)/16000)
    return scores(w,a[None])[0]
def panel(w,A,Y,mask):
    y=Y[mask];z=scores(w,A[mask]).argmax(1)
    return np.bincount(4*y+z,minlength=16).reshape(4,4).tolist()
