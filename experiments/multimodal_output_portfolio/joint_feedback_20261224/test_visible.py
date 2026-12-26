"""Exhaustive small integer boxes and full-range PCM arithmetic."""
import numpy as np
from itertools import product
from visible import improvement
from saved import check


def test():
    rng = np.random.default_rng(4612)
    y = np.array(list(product(range(-2,3),repeat=4)),dtype=np.int64)
    for i in range(512):
        a,b,x = rng.integers(-2,3,(3,4),dtype=np.int64)
        k = rng.integers(0,2,4).astype(bool)
        q = y[np.all(y[:,k]==x[k],axis=1)]
        ref = np.min(np.sum((q-a)**2-(q-b)**2,axis=1))
        check(ref==improvement(a,b,x,k,-2,2),"integer minimum")
        check(improvement(np.where(k,x,a),np.where(k,x,b),x,k,-2,2)<=0,"incumbent")
    lo = np.full(16000,-32768,dtype=np.int64)
    hi = np.full(16000,32767,dtype=np.int64)
    check(improvement(lo,hi,lo,np.zeros(16000,bool),-32768,32767)==-16000*65535**2,"PCM cap")
    print(dict(boxes=512,vertices_and_interior=625,pcm=1))


if __name__=="__main__":
    test()
