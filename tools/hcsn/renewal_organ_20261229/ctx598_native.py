"""A 598-column direct role write, separate domain mask and integer cost.
No graph outputs or evaluation rows are stored in this layer.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json,base64,ctypes as ct
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ctx598_build import ELF
N=598
S=1<<32
CAP=1<<61
INF=1<<62
def check(x,why):
    if not x:raise ValueError(why)
def sha(b):return sha256(b).hexdigest()
def quantize(x):
    check(np.isfinite(x).all() and x.min()>=0 and x.max()<4096,'integer input')
    return np.rint(x.astype('f8')*S).astype('<i8')
def weight(tag,bias,active):
    check(tag.shape==bias.shape==active.shape==(N,),'shape')
    check(tag.min()>0 and tag.max()<CAP and bias.min()>=0 and bias.max()<CAP,'range')
    return np.stack((np.where(active,tag,0),bias),axis=-1).astype('<u8')
class Min:
    def __init__(self,elf):
        raw=elf.read_bytes()
        if elf.suffix=='.b64':raw=base64.b64decode(raw,validate=True)
        check(sha(raw)==ELF,'native')
        with TemporaryDirectory() as d:
            p=Path(d)/'ctx598.so'
            p.write_bytes(raw)
            self.lib=ct.CDLL(str(p))
        self.fn=self.lib.ctx598
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        self.calls=self.rows=0
    def call(self,x,w,y):
        check(all(a.flags.c_contiguous and a.dtype=='<u8' for a in (x,w,y)) and y.flags.writeable,'buffers')
        return int(self.fn(x.ctypes.data,x.nbytes,w.ctypes.data,w.nbytes,y.ctypes.data,y.nbytes))
    def score(self,d,domains,w,verify=True):
        check(d.dtype=='<i8' and d.shape==domains.shape+(N,) and d.min()>=0 and d.max()<CAP,'distance')
        check(w.shape==(N,2) and domains.min()>=0 and domains.max()<CAP and w.max()<CAP,'format')
        table=np.ascontiguousarray(w,dtype='<u8')
        a=np.empty((domains.size,N+1),dtype='<u8')
        a[:,0]=domains.ravel()
        a[:,1:]=d.reshape(-1,N)
        out=np.empty((len(a),2),dtype='<u8')
        for j in range(0,len(a),128):
            check(self.call(a[j:j+128],table,out[j:j+128])==0,'HIA')
            self.calls+=1
        self.rows+=len(a)
        if verify:
            scores=np.where((a[:,:1]&table[:,0])!=0,a[:,1:]+table[:,1],np.uint64(INF))
            idx=scores.argmin(axis=1)
            best=scores[np.arange(len(idx)),idx]
            check(np.array_equal(out[:,0],best) and np.array_equal(out[:,1],np.where(best==INF,N,idx)),'reference')
        return tuple(out[:,i].reshape(domains.shape).astype('<i8') for i in range(2))
def test(elf):
    op=Min(elf)
    rng=np.random.default_rng(281)
    hd=sha256()
    trials=0
    for k in (1,2,16,127,128,129,321):
        w=np.zeros((N,2),dtype='<u8')
        x=np.zeros((k,N),dtype='<i8')
        h=np.zeros(k,dtype='<i8')
        for z in range(7):
            if z==1:h[:]=1;w[:,0]=1
            if z==2:x[:]=CAP-1;w[:,1]=CAP-1
            if z>=3:
                hi=[2,10561,2**32,CAP][z-3]
                h[:]=rng.integers(0,1<<13,size=k)
                w[:,0]=1<<rng.integers(0,24,size=N)
                w[:,1]=rng.integers(0,hi,size=N)
                x[:]=rng.integers(0,hi,size=x.shape)
            v,i=op.score(x,h,w)
            if z==0:check((i==N).all() and (v==INF).all(),'empty support')
            if z in (1,2):check((i==0).all() and (v==(0 if z==1 else INF-2)).all(),'tie')
            hd.update(v.tobytes());hd.update(i.tobytes())
            trials+=len(v)
    w=np.zeros((N,2),dtype='<u8')
    a=np.zeros((129,N+1),dtype='<u8')
    b=np.zeros((129,2),dtype='<u8')
    for x,p,y in ((a,w,b),(a[:0],w,b[:0]),(a[:1,:-1],w,b[:1]),(a[:1],w[:-1],b[:1]),(a[:1],w,b[:2])):
        check(op.call(x,p,y)==1,'shape accepted')
    for u in (a[:1,1:],w[:,1]):
        u.fill(CAP)
        check(op.call(a[:1],w,b[:1])==1,'value accepted')
        u.fill(0)
    return dict(digest=hd.hexdigest(),decisions=trials,pairs=trials*N,invalid=7,calls=op.calls,
            source=sha(Path(__file__).read_bytes()),elf=ELF)
if __name__=='__main__':
    print(json.dumps(test(Path(sys.argv[1])),indent=1,sort_keys=True))
