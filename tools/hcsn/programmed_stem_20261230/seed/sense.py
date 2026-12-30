"""Direct, immutable sensor weights and a new local copy of the disjoint table field."""
from pathlib import Path
from hashlib import sha256
import base64,zlib,struct
import numpy as np
from selective_edit import gate as G
from knowledge_stem import direct as D
ROOT=Path(__file__).resolve().parents[1]
B=ROOT/'knowledge_distill'


def need(cond):
    if not cond:raise ValueError('outside seed contract')


def unpack(path,pin):
    raw=zlib.decompress(base64.b64decode(path.read_bytes().strip(),validate=True))
    need(sha256(raw).hexdigest()==pin)
    return raw


def coded(group):
    need(type(group)==int and group in (0,1))
    raw=unpack(B/'TEST.i32.z.base64','aa1449ca4c175d848ae963223b3f4d83dfd3f5a8549c902dbf7f301d7a63872d')
    return np.frombuffer(raw,'<i4').reshape(2,3,10,384)[group]


def integers(x,shape,lo,hi):
    def check_list(z,dims):
        if not dims:return type(z)==int
        return type(z) in (list,tuple) and len(z)==dims[0] and all(check_list(v,dims[1:]) for v in z)
    need(isinstance(x,np.ndarray) or check_list(x,shape))
    a=np.asarray(x)
    need(a.dtype.kind in 'iu' and a.shape==shape and int(a.min())>=lo and int(a.max())<=hi)
    return a


def observe(pen,grid,pcm):
    need(type(pcm) in (list,tuple) and 200<=len(pcm)<=4096)
    p=integers(pen,(8,2),0,100).astype('f8')
    x=integers(grid,(8,8),0,16)
    y=integers(pcm,(len(pcm),),-32768,32767).astype('<i2')
    need(np.ptp(p,axis=0).max()>0 and np.ptp(x)>0 and np.max(np.abs(y.astype('i4')))>0)
    drives=(D.pen(p[None]/50.-1),D.optical(x[None]),D.voice([y]))
    return np.stack([np.rint(D.field(a,'full',backend='hia48').astype('f8')*(1<<24)).astype('<i4') for a in drives])


class Digit:
    def __init__(self):
        raw=unpack(B/'KEYS.i32.z.base64','9ed739d908da806c021146b0e6eff25644555d5ca663f5b27ef481e04b884ab5')
        w=np.frombuffer(raw,'<i4').reshape(3,40,384)
        d=unpack(ROOT/'cue_edit/DELTA.z.base64','065dda1ffa7ed8ac9a798db39d17cbfa5a03308fb0496cda8d31d65a98c4b950')
        need(d[:8]==b'HSCDEL01')
        i=8
        self.rows=[]
        self.tau=[]
        for v,size in zip(w,(18,11,0),strict=True):
            n,t=struct.unpack_from('<IQ',d,i)
            i+=12
            need(n==size and 0<t<=G.BOUND)
            labels=np.frombuffer(d,'u1',n,i)
            i+=n
            rows=np.frombuffer(d,'<i4',n*384,i).reshape(n,384)
            i+=n*384*4
            params=np.vstack([v,rows])
            classes=np.concatenate([np.arange(40)%10,labels])
            need(np.max(classes)<10)
            params.flags.writeable=classes.flags.writeable=False
            self.rows.append((params,classes))
            self.tau.append(t)
        need(i==len(d))
        self.parent_hash=sha256(raw).hexdigest()
        self.child_hash=sha256(raw+d).hexdigest()

    def classify(self,x,augmented):
        need(x.ndim==3 and x.shape[0]==3 and 0<x.shape[1]<=128 and x.shape[2]==384)
        p=[G.scores(a,w[:40],ids[:40]) for a,(w,ids) in zip(x,self.rows,strict=True)]
        old=G.agree([G.high(a) for a in p])
        if not augmented:return old
        q=[G.scores(a,w,ids) for a,(w,ids) in zip(x,self.rows,strict=True)]
        return G.fuse(p,q,self.tau)['selective']
