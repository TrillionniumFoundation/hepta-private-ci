"""Compare hand-wired depth delays. Lightweight simulation of nonzero channels only."""
import sys,json
from pathlib import Path
import numpy as np
from tools.hcsn.grounded_stem_20261230 import scale_replay as r
E=1e-6
H=1024
F=28
S=1/np.sqrt(24)
B=.01
def words():
    a=np.random.default_rng(449).integers(0,2,(24,113,F),dtype=np.int32)*2-1
    a[0]=1
    a[1]=-1
    a[2,::2]=-1
    a[2,1::2]=1
    a[3:5,0:8]=1
    a[5,::]=a[5,:,:1]
    a[6,:,:]=np.where(np.arange(113)[:,None]%5,1,-1)
    return a
def approx(x,gain=360,shift=.013,drive=.50756,cal=.7446,clock=10.,coeff=.26,scale=1.):
    sz=x.shape
    x=x.astype('f4')
    target=x
    u=x/np.float32(np.sqrt(F))
    time=np.full(sz,clock,dtype='f4')
    ref=r.flow(np.full((1,x.shape[1],1),drive,dtype='f4'),np.zeros((1,x.shape[1],1),'f4'))
    ref=(ref-.375)*6/cal
    norm=(u*u).sum(2,keepdims=True)
    stats=[]
    for k in range(1,13):
        adj=np.sqrt((k/H+E)/(norm/H+E))
        d=u*(2*np.sqrt(F))*adj
        z=r.flow(d,time)-r.flow(-d,time)
        norm+=((B*B/F)*(z*z)).sum(2,keepdims=True)
        adj=np.sqrt((k/H+E)/(norm/H+E))
        y=(z-u*(coeff*np.sqrt(F)))*adj
        g=gain*(y+shift)
        f=(2*r.sigmoid(g)-1)*ref*scale
        target=np.concatenate((np.ones_like(x[:,:1]),target[:,:-1]),axis=1)
        norm+=np.mean(f*f,axis=2,keepdims=True)
        e=(f*target)
        stats.append([k,int((e[:,k:]<=0).sum()),int((e[:,:k]<=0).sum()),float(e.min()),
                     float((e[:,k:]).min()),float(g.min()),float(g.max()),float(np.min(y*target))])
        u=f/np.sqrt(F)
    return stats

if __name__=='__main__':
    a=words()
    for q in [(.013,360),(.013,380),(.0125,400),(.0135,390),(.014,390),(.012,380)]:
        with np.errstate(over='ignore'):
            z=approx(a,q[1],q[0])
        print(q,[x[1] for x in z],z[-1])
