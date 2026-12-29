"""Two bounded native HIA calls recover all 89 paired logical scores."""
import numpy as np
from tools.hcsn.early_probe_20261228.probe import Probe,BATCH,pack,validate
if __package__:
    from .fusion import Q,Q24,original,require
else:
    from fusion import Q,Q24,original,require

ARTIFACT = 'c27b8009786cccc47aac58d318e710d5c55dabd736d506ee767dc9cbcff13a51'


class Native:
    def __init__(self):
        self.impl = Probe()
        require(self.impl.info['artifact_sha256']==ARTIFACT,'compiled native artifact')
        self.invocations = 0

    def _run(self,d,t):
        validate(d,t)
        require(0<len(d)<=BATCH,'native lane bound')
        data = pack(d,t)
        target = np.empty((len(d),234),dtype='<i8')
        status = self.impl.fn(data.ctypes.data,data.nbytes,target.ctypes.data,target.nbytes)
        require(status==0,'native rejection')
        self.invocations += 1
        return target[:,:231].reshape(-1,77,3)[:,:,2]

    def read(self,triplet):
        n = len(triplet[0][0])
        first = self._run(*triplet[0])
        d = np.zeros((n,77,2),dtype='<f4')
        t = np.zeros_like(d)
        for j,(a,b) in enumerate(triplet[1:]):
            d[:,6*j:6*j+6] = a
            t[:,6*j:6*j+6] = b
        both = self._run(d,t)
        require(np.all(both[:,12:]==0),'inactive padding')
        # Discard global top-2 fields, since each role has a different label space.
        return first,both[:,:6],both[:,6:12]


def owner_output(words,codes,enabled):
    # Exact Q29 = 32 * high + remainder. All physical words stay inside signed Q24 bounds.
    scores = np.column_stack(words)
    n = len(scores)
    require(scores.shape==(n,89) and codes.shape==(n,4) and enabled.shape==(n,4),'shared feature count')
    f = np.empty((n,186),dtype='<i8')
    f[:,:178:2] = scores//32
    f[:,1:178:2] = scores%32
    f[:,178:182] = np.rint(original.VALUES[codes]*Q24)
    f[:,182:] = enabled.astype('<i8')*Q24
    for j,(l,r) in enumerate([(0,154),(154,166),(166,178),(178,182)]):
        f[~enabled[:,j],l:r] = 0
    require(np.max(abs(f))<=8*Q24,'output domain')
    return f


def recover(f):
    header = f[:,182:]
    require(f.dtype=='<i8' and f.ndim==2 and f.shape[1]==186 and np.max(abs(f))<=8*Q24 and
            np.all((header==0)|(header==Q24)),'feature domain')
    extra = f[:,1:178:2]
    require(np.min(extra)>=0 and np.max(extra)<32,'low parts')
    scores = f[:,:178:2]*32+extra
    return (scores[:,:77],scores[:,77:83],scores[:,83:89]),f[:,178:182]/Q24,header==Q24
