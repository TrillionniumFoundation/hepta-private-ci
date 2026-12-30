"""Only pinned grayscale arrays. Never read class or digit-ID fields."""
from pathlib import Path
from hashlib import sha256
import gzip,bz2,io
import numpy as np

ROOT=Path(__file__).resolve().parent
DIGITS='09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22'
USPS='dd652f33aa679d1a71662a0df49b75dac30b616dac1a51c353fd21109301782a'


def read(name,identity):
    raw=(ROOT/name).read_bytes()
    if sha256(raw).hexdigest()!=identity:raise ValueError(name)
    return raw


def uci(split):
    x=np.loadtxt(io.BytesIO(gzip.decompress(read('digits.csv.gz',DIGITS))),
                 delimiter=',',usecols=range(64)).reshape(1797,8,8)/16
    return x[np.isin(np.arange(len(x))%7,dict(train=[0,1],update=[2,3,4],hold=[5,6])[split])]


def postal():
    raw=bz2.decompress(read('zip.test.RData',USPS))
    if len(raw)!=4126486:raise ValueError('size')
    # No runtime deserialization. Skip the first column of R's column-major matrix.
    data=np.frombuffer(raw,dtype='>f8',count=2007*256,offset=51+2007*8)
    return (data.reshape(256,2007).T.reshape(-1,16,16)+1)/2


def expand(x,interpolate=False):
    n=x.shape[1]
    if not interpolate:
        idx=np.arange(28)*n//28
        return x[:,idx,:][:,:,idx].reshape(-1,784)
    t=np.clip((np.arange(28)+.5)*n/28-.5,0,n-1)
    k=t.astype(int)
    basis=np.eye(n)[k]*(1-(t-k))[:,None]+np.eye(n)[np.minimum(k+1,n-1)]*(t-k)[:,None]
    return np.clip((basis@x@basis.T).reshape(-1,784),0.,1.)
