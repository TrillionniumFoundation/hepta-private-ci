"""Exhaust all positive binary32 clocks from 20 through 28 on this CPU."""
from hashlib import sha256
import json
import numpy as np


def levels(x):
    return .05+.95/(1+np.exp(-x))


def certify():
    lo,hi=map(int,np.array([20,28],dtype='<f4').view('<u4'))
    count=bad=0
    peak=0.
    digest=sha256()
    for first in range(lo,hi+1,32768):
        words=np.arange(first,min(hi+1,first+32768),dtype='<u4')
        clock=words.view('<f4')
        step=levels(clock)
        if step.dtype!=np.dtype('<f4') or not np.isfinite(step).all():
            raise ValueError('clock backend')
        peak=max(peak,float(np.max(np.exp(-clock))))
        bad+=int(np.count_nonzero(step!=1))
        count+=step.size
        digest.update(step.data)
    if count!=hi-lo+1:
        raise ValueError('interval extent')
    return dict(min_word=lo,max_word=hi,count=count,steps_different_from_one=bad,peak_exp=peak,
                half_ulp_at_one=2**-24,step_sha256=digest.hexdigest(),numpy=np.__version__,
                outside_step=float(levels(np.array([4],dtype='<f4'))[0]))


if __name__=='__main__':
    print(json.dumps(certify(),indent=2,sort_keys=True))
