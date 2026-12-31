"""Closed-form supervised linear assignment for the independent six-bit packet."""
import struct,hashlib
import numpy as np
from micro import need,decode,FMT,Q
import rhythm as r


def fit_linear(x,y,reg):
    mean=x.mean(0)
    xc=x-mean
    w=np.linalg.solve(xc.T@xc+reg*np.eye(x.shape[1]),xc.T@np.eye(10)[y])
    return w,.1-mean@w


def header(spec,dt,power,mix,span,cut,gap,contrast=2.2,flips=4.):
    args=dict(n=8,g=.5,f=.8,norm=.65,lifter=0.,compress=0.,anchor=0.,dct=True)
    args.update(spec)
    need(args['n']==8)
    return (b'LST1',8,16,span,int(args['dct']),args['g'],args['f'],args['norm'],
            args['lifter'],args['compress'],args['anchor'],dt,power,*mix,cut,gap,
            .96,30.,3775.,contrast,flips)


def packet(head,w,bias):
    need(w.shape==(128,10) and bias.shape==(10,))
    scale=np.abs(w).max(0)/Q
    q=np.rint(w/scale).astype(np.int32)
    bits=((q.T.reshape(-1,1)+Q)>>np.arange(6))&1
    raw=struct.pack(FMT,*head,*scale,*bias)+np.packbits(bits.astype('u1'),bitorder='little').tobytes()
    out=raw+hashlib.sha256(raw).digest()
    kw,dt,p,mix,span,z,b,*_=decode(out)
    need(np.all(abs(z-w)<=.501*scale))
    return out


def front(spec,cfg):
    # Match float32 header storage before fitting.
    head=header(**cfg)
    stub=packet(head,np.ones((128,10)),np.zeros(10))
    kw,dt,power,mix,span,*_=decode(stub)
    seq=np.stack([r.drive(s,**kw)for s in spec])
    return r.vectors(r.expose(seq,dt=dt,strength=power),span,mix)
