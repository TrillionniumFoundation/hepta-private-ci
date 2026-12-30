"""Directly assigned phase weights. Only state words cross the reconstruction boundary."""
import sys,os
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from hia_q38 import Q,S,ELF,CarryNative

D=63/64
O=7/16
G=3/8

def check(ok,why):
    if not ok: raise ValueError(why)

def digest(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def dct(n,indices):
    k=np.asarray(list(indices),dtype=np.float64)[:,None]
    u=np.arange(n,dtype=np.float64)[None,:]
    return np.cos((np.pi/n)*k*(u+.5))*np.sqrt(np.where(k==0,1.,2.)/n)

def design(kind):
    check(kind in ('image','speech'),'modality')
    if kind=='image':
        m=dct(28,range(8))
        return np.kron(m,m),28
    return dct(4096,range(110,174)),64

def weights(a,t,rate=D):
    n,width=a.shape
    check(n%16==0 and width%t==0,'dimensions')
    w=a.reshape(n,t,-1).transpose(1,0,2)
    l=np.abs(w).sum(2).max()
    temporal=(rate**np.arange(t))[:,None,None]
    return np.ascontiguousarray(w*temporal/l),l/(G*(1-D)*D**(t-1))

def save_load(folder,tag,**arrays):
    p=folder/(tag+'.npz')
    with p.open('xb') as f: np.savez(f,**arrays)
    with np.load(p,allow_pickle=False) as z:
        check(set(z.files)==set(arrays),'fields')
        out={k:z[k] for k in z.files}
    for k,x in arrays.items():
        y=out[k]
        check(x.shape==y.shape and x.dtype==y.dtype and digest(x)==digest(y),'reload')
    return out

class Fixed:
    # 16 independent lanes per call. The last four outputs have a zero row.
    def __init__(self):
        self.h=CarryNative()
        self.calls=0
        c=np.zeros((20,5),dtype='<i8')
        c[:16]=[(i,i+16,S*63//64,S//64,0) for i in range(16)]
        self.c=c.tobytes()
        self.zero=bytes(160)
    def advance(self,state,drive):
        check(state.shape==drive.shape and state.size%16==0,'lane shape')
        check(state.dtype==drive.dtype==np.dtype('<i8'),'lane type')
        x=np.concatenate((state.reshape(-1,16),drive.reshape(-1,16)),axis=1)
        check(x.min()>=0 and x.max()<=Q,'lane range')
        expected=63*x[:,:16]+x[:,16:]
        out=bytearray(len(x)*320)
        run=self.h._execute
        for i,row in enumerate(x):
            s,r=run(self.c,row.tobytes(),self.zero)
            out[320*i:320*i+320]=s+r
        self.calls+=len(x)
        got=np.frombuffer(out,dtype='<i8').reshape(-1,2,20)
        check(not got[:,:,16:].any(),'unused writes')
        check(np.array_equal(got[:,0,:16],expected//64),'Q24 boundary')
        check(np.array_equal(got[:,1,:16],(expected%64)*(S//64)),'Q38 remainder')
        return got[:,0,:16].copy().reshape(state.shape)
    def encode(self,x,w):
        t,n,b=w.shape
        check(x.shape[1]==t*b and np.isfinite(x).all() and np.max(np.abs(x))<=1,'domain')
        y=np.full((len(x),n),int(O*Q),dtype='<i8')
        for j in range(t):
            v=x[:,j*b:(j+1)*b]@w[j].T
            check(np.max(np.abs(v))<=1+2e-14,'normalized projection')
            drive=np.rint((O+G*v)*Q).astype('<i8')
            y=self.advance(y,drive)
        return y

def decode(state,readout,kind):
    check(state.dtype==np.dtype('<i8') and state.ndim==2 and state.shape[1]==len(readout)
          and state.min()>=0 and state.max()<=Q,'decode')
    return np.clip((state.astype(np.float64)/Q-O)@readout,0. if kind=='image' else -1.,1.)

def block64(x,kind,mean=True):
    t=28 if kind=='image' else 64
    x3=x.reshape(-1,t,t)
    y=np.empty_like(x3)
    for i in np.array_split(np.arange(t),8 if kind=='image' else t):
        for j in np.array_split(np.arange(t),8 if kind=='image' else 1):
            part=x3[:,i[0]:i[-1]+1,j[0]:j[-1]+1]
            val=part.mean((1,2)) if mean else part[:,len(i)//2,len(j)//2]
            y[:,i[0]:i[-1]+1,j[0]:j[-1]+1]=val[:,None,None]
    return y.reshape(x.shape)

def assign(out,kind):
    a,t=design(kind)
    check(np.max(np.abs(a@a.T-np.eye(64)))<1e-12,'basis')
    w,r=weights(a,t)
    plain,_=weights(a,t,rate=1.)
    b=save_load(out,kind+'_parameter',write=w,read=a*r,uncompensated=plain)
    # Rounding only. The use of binary64 projections is checked separately.
    code_error=(1+.5/64)*(1-D**t)/(1-D)/Q
    bound=code_error*np.max(np.abs(b['read']).sum(0))
    return a,b,dict(weights={k:digest(v) for k,v in b.items()},read_scale=float(r),
        rounding_bound=float(bound),terminal_words=64,state_bits=24,events=t)
