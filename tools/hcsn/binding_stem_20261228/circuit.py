"""Direct transition readout, finite HCSN codebook and orthogonal fast weights."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
from time import monotonic

import numpy as np

from ..renewal_evidence_20261228.runtime import Reader
from ..renewal_evidence_20261228.program import encode
from ..renewal_evidence_20261228.spectral import columns
from ..renewal_evidence_20261228.evaluate import controls

N = 16
CODE = np.array([[1 if (i>>j)&1 else -1 for j in range(4)] for i in range(N)]+[[0]*4],np.float32)
H = np.array([[(-1)**((i&j).bit_count()) for j in range(N)] for i in range(N)],np.float32)/4
HH = np.kron(H,H)
SIZES = ('0.1B','0.5B','1B')


def fingerprint(a):
    return sha256(np.ascontiguousarray(a,dtype='<f4').tobytes()).hexdigest()


def inputs():
    pairs = np.array([(a,b,N) for a in range(N+1) for b in range(N)])
    v = CODE[pairs]
    return encode(v,abs(v),np.zeros_like(v),np.ones_like(v))


def table(scores):
    if scores.shape!=(272,4) or not np.isfinite(scores).all():
        raise ValueError('unexpected transition scores')
    index = (scores>0).astype(np.int64) @ (1<<np.arange(4))
    index[abs(scores).min(axis=1)<.05] = N
    return index.reshape(N+1,N)


def dictionary():
    return np.tile(np.arange(N),(N+1,1))


def calibrate_free(path,size,output):
    x = inputs()
    start = monotonic()
    with Reader(path/size) as model:
        h,heads,_ = model.forward(x)
        if model.used != set(model.tensors) or model.size!=size:
            raise ValueError('incomplete parent path')
        d = model.cfg.width
        c = columns(d)
        w = ((.90*c[:,32:36]+.10*c[:,36:40]).T*(8/math.sqrt(d))).astype('<f4')
        main = h[:,-1]@w.T
        old = heads['MEM'][:,-1]
        reference = old+.9*heads['LEARN'][:,-1]
        if abs(reference-main).max()>2e-5:
            raise ValueError('readout mismatch')
        _,zero,_ = model.forward(x[:1,-1:],reset=True)
        reset = np.repeat(zero['MEM'][:,-1]+.9*zero['LEARN'][:,-1],len(x),axis=0)
        # Existing compact dual time constant control, equal fast and slow.
        equal = 2*controls(x)['compact'][:,-1]-1
        paths = {'main':main,'slow':old,'compact_equal':equal,'reset':reset}
        fp = dict(preset=size,seconds=monotonic()-start,parent=model.identity,
                  tensor_count=len(model.used),readout=fingerprint(w),
                  input_sha256=fingerprint(x),positions=len(x)*3+1,
                  peak_identity_error=float(abs(main-reference).max()),
                  measurements={k:dict(min_abs=float(abs(v).min()),sha256=fingerprint(v),
                                     correct=int((table(v)==dictionary()).sum()),
                                     refused=int((table(v)==N).sum())) for k,v in paths.items()})
        np.savez_compressed(output/(size+'.npz'),weight=w,manifest=model.identity,**paths)
        return fp


class Memory:
    """F' = F + (v-Fk) k^T. None denotes the zero value (explicit erase)."""
    def __init__(self,transition):
        if transition.shape!=(N+1,N) or transition.min()<0 or transition.max()>N:
            raise ValueError('invalid transition')
        self.transition = transition
        self.fields = {}
        self.count = self.refused = self.changed = 0

    def _binding(self,name,args):
        if not 1<=len(args)<=2 or not all(0<=k<N for k in args):
            raise ValueError('invalid key')
        k = H[args[0]] if len(args)==1 else HH[N*args[0]+args[1]]
        if name not in self.fields:
            self.fields[name] = np.zeros((4,len(k)),np.float32)
        return self.fields[name],k

    def get(self,name,*args):
        f,k = self._binding(name,args)
        v = f@k
        if not v.any():
            return None
        if not (abs(v)==1).all():
            raise ArithmeticError('non-bipolar field')
        return int(v[0]>0)+2*int(v[1]>0)+4*int(v[2]>0)+8*int(v[3]>0)

    def put(self,name,value,*args):
        f,k = self._binding(name,args)
        before = self.get(name,*args)
        old = N if before is None else before
        self.count += 1
        if value is None:
            chosen = N
        else:
            if not 0<=value<N:
                raise ValueError('invalid value')
            chosen = int(self.transition[old,value])
            if chosen == N:
                self.refused += 1
                return
        self.changed += int(chosen!=old)
        f += (CODE[chosen]-CODE[old])[:,None]*k
        observed = self.get(name,*args)
        if observed!=(None if chosen==N else chosen):
            raise ArithmeticError('field energy update failed')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path)
    parser.add_argument('output',type=Path)
    a = parser.parse_args()
    a.output.mkdir(parents=True,exist_ok=False)
    for size in SIZES:
        print(json.dumps(calibrate_free(a.models,size,a.output)),flush=True)
