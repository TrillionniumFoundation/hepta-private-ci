"""Fixed FP64 HCSN followed by a declared Q18 hidden interface. No class targets."""
from pathlib import Path
import bz2,gzip,io,sys
from hashlib import sha256
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import decoder_hcsn as h
Q=1<<18
R=1<<20
S=Q*R
USPS='dd652f33aa679d1a71662a0df49b75dac30b616dac1a51c353fd21109301782a'


def need(ok,msg):
    if not ok:raise ValueError(msg)


def uci():
    raw=(ROOT/'digits.csv.gz').read_bytes()
    need(sha256(raw).hexdigest()==h.DIGITS_SHA,'digits')
    x=np.loadtxt(io.BytesIO(gzip.decompress(raw)),delimiter=',',usecols=range(64))
    need(x.shape==(1797,64),'shape')
    return x.reshape(-1,8,8)/16


def postal():
    # Fixed length binary read only. No R runtime or object deserialization.
    raw=(ROOT/'zip.test.RData').read_bytes()
    need(sha256(raw).hexdigest()==USPS,'postal')
    b=bz2.decompress(raw)
    head='524458320a580a0000000200020f0000020300000004020000000100040009000000087a69702e746573740000020e0007ded7'
    need(len(b)==4126486 and b[:51].hex()==head,'header')
    x=np.frombuffer(b,dtype='>f8',offset=51+2007*8,count=2007*256)
    need(np.all(np.abs(x)<=1),'range')
    return (x.reshape(256,2007).T.reshape(-1,16,16)+1)/2


def view(x):
    a=np.arange(28)*x.shape[1]//28
    return x[:,a,:][:,:,a].reshape(-1,784)


def parts():
    x=uci()
    g=np.arange(len(x))%7
    return view(x[g<2]),view(x[(g>=2)&(g<5)]),view(x[g>=5])


def body():
    P=h.parameters('image')
    rng=np.random.default_rng(611229)
    def dy(n,m,scale):return rng.integers(-16,17,(n,m))/scale
    P['proj']=dy(32,28,64)
    for k in range(2):
        P[str(k)+'drive']=(dy(32,32,128),dy(1,32,128)[0])
        P[str(k)+'time']=(dy(32,32,256),np.full(32,-4.5))
        P[str(k)+'gate']=(dy(32,32,128),dy(1,32,128)[0])
        P[str(k)+'out']=(dy(32,32,128),dy(1,32,128)[0])
    P['d1']=dy(64,128,32)
    # Fixed centering, independent of any image or class.
    P['b1']=-P['d1']@np.tile(np.repeat([-.25,.25],32),2)
    return P


def keys(x):
    hidden=h.encode('image',x,np.full(len(x),784),body())
    return np.c_[np.rint(hidden*Q).astype(np.int64),np.full(len(x),Q,dtype=np.int64)]


def parent(old):
    w=np.random.default_rng(3351).integers(-4,5,(64,784))*512
    b=np.rint(.70*(old.mean(0)-.5)*R).astype(np.int64)
    return np.vstack([w,b])


def logits(X,W):
    return (X.astype(float)@W.astype(float))/S
