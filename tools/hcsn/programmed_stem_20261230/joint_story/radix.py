"""STY1 projected control, byte-state transducer, direct shift control. No corpus logic."""
from pathlib import Path
import hashlib,struct,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'joint_export'))
import grid_model
from model import K,check,project
from arithmetic import step
VOTE=bytes.fromhex('41475231e703cf0702ffff02ff0202ffff0202ffffffff02ffffffff02ffffff')
VOTE_PAGE='87c03d994332df6aacf4a5f55ab1b09ad2209ab2bcad68f2d5c6d3bc384e0ab8'
VOTE_MATRIX='0d12fc9bf0db701aa6bc5fbe2fe70e5b167c0f33ca75ee76ad2d4ce09da5d61c'
START=71264
FORM=struct.Struct('<4s4B2f36B')
F=np.float32
def digest(raw):return hashlib.sha256(raw).hexdigest()

def program():
    # Relative masses from rough English frequencies, set without measuring the text.
    abc=(82,15,28,43,127,22,20,61,70,2,8,40,24,67,75,19,1,60,63,91,28,10,24,2,20,1)
    # Space, CR, LF, comma, dot, !, ?, apostrophe, UTF-8 E2 lead, uppercase divisor.
    return FORM.pack(b'STY1',8,8,3,10,1.,-1.,*abc,230,18,18,15,12,3,3,5,14,20)

def child(physical=None):
    obj,hashes=grid_model.load()
    m,b,q,inv,c=obj
    page=b[34].ravel()
    page[71008:START]=np.unpackbits(np.frombuffer(VOTE,'u1'),bitorder='little')
    check(K.sha(page)==VOTE_PAGE and not page[START:].any(),'vote')
    old=page.copy()
    original,parent=project(obj,None,34)
    check(K.sha(original)==VOTE_MATRIX and np.array_equal((parent>0).ravel(),old),'parent projection')
    if physical is not None:check(physical.read_bytes()==original.tobytes(),'physical reference')
    page[START:]=np.unpackbits(np.frombuffer(program(),'u1'),bitorder='little')
    m.update(edition='sty1',parent_target=K.sha(np.concatenate([b[:34],old.reshape(1,*b.shape[1:]),b[35:]])),
             target=K.sha(b),adapter='direct-bank-10-sty1')
    out,scores=project(obj,None,34)
    seen=(scores>0).astype('u1').ravel()
    check(np.array_equal(seen,page) and np.array_equal(seen[:START],old[:START]),'page')
    hashes['blocks.34.out.weight']=K.sha(out)
    recovered=np.packbits(seen[START:],bitorder='little').tobytes()
    check(recovered==program(),'control')
    flip=out!=original
    info=dict(parent=VOTE_MATRIX,parent_page=VOTE_PAGE,target=m['target'],parent_target=m['parent_target'],
              projected=K.sha(seen),matrix=K.sha(out),flips=int((old!=seen).sum()),minimum=float(abs(scores).min()),
              scalars=int(flip.sum()),columns=int(flip.any(axis=0).sum()),norm=float(np.linalg.norm(out.astype('f8')-original)),
              retained=START,packed=recovered.hex(),scores=K.sha(scores))
    return (obj,hashes),out,recovered,info

class Clock:
    def __init__(self,raw):
        magic,n,self.depth,self.radix,inv,x0,x1,*mass=FORM.unpack(raw)
        check(magic==b'STY1' and (n,self.depth,self.radix,inv)==(8,8,3,10) and x0>x1,'layout')
        self.alpha=1./inv
        v=np.full(256,.01)
        v[97:123]=mass[:26]
        v[65:91]=v[97:123]/mass[-1]
        v[[32,13,10,44,46,33,63,39,226]]=mass[26:-1]
        # Nonzero fallback for continuation bytes. No lookahead.
        v[128:192]=v[226]*2/64
        self.manual=v/v.sum()
        self.x=x=np.array([x0,x1],dtype='f4')
        u=.825-x
        y=u.clip(min=0)
        r=np.exp(-y)
        f=np.where(u>=0,(.625+.5*y)*(r*r),1-.375*np.exp(2*np.minimum(u,0)))
        lam=.5+f
        self.eq=.5/lam
        self.dt=np.log(F(self.radix))/lam
        check(.05<min(self.dt)/3<max(self.dt)/3<1 and self.eq[0]<.5<self.eq[1],'times')
        check(self.dt.dtype==self.eq.dtype==F,'precision')

    def contexts(self,x,mode='clock'):
        check(x.ndim==2 and x.shape[1]<=64 and x.min()>=0 and x.max()<256,'window')
        check(mode in ['clock','single','fixed','late','q16'],'mode')
        batch,T=x.shape
        idx=np.unpackbits(x.astype('u1')[...,None],axis=2,bitorder='little')
        span=1 if mode=='single' else 3
        dt=self.dt.copy()
        if mode=='fixed':dt[:]=dt.mean()
        if mode=='late':dt*=F(1.01)
        b=a=np.full((batch,8),.5,dtype='f4')
        states=np.empty((batch,T,8),dtype='f4')
        for j in range(T):
            drive=self.x[idx[:,j]]
            times=dt[idx[:,j]]/span
            for _ in range(span):b,a=step(drive,times,b,a)
            if mode=='q16':
                a=np.rint(a*65535.)/65535.
                b=np.rint(b*65535.)/65535.
            states[:,j]=a
        check(np.isfinite(b).all() and states.dtype==a.dtype==b.dtype==F,'state')
        z=(states-self.eq[0])/(self.eq[1]-self.eq[0])
        latest=np.empty((self.depth,batch,T),'u1')
        for lag in range(self.depth):
            decision=z>.5
            latest[lag]=np.packbits(decision,axis=2,bitorder='little')[:,:,0]
            z=self.radix*z-(self.radix-1)*decision.astype('f4')
        # No input bytes used in decoding. Mask the absent prefix by length alone.
        keys=np.zeros((self.depth,batch,T),'<u8')
        v=np.zeros((batch,T),'<u8')
        for lag in range(self.depth):
            v|=latest[lag].astype('<u8')<<(8*lag)
            keys[lag,:,lag:]=v[:,lag:]
        return keys.reshape(self.depth,-1),digest(states.tobytes()+b.tobytes())

def direct(x,k=8):
    rows,T=x.shape
    keys=np.zeros((k,rows,T),'<u8')
    keys[0]=x
    for j in range(1,k):
        keys[j,:,j:]=(keys[j-1,:,j-1:T-1]<<8)|keys[0,:,j:]
    return keys.reshape(k,-1)
