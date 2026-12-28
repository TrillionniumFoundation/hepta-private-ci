"""Audit repeated-signal underflow and pair timings on a rescaled input."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k] = '1'
import sys,json
import numpy as np
from verify import timed
from fast import Reduced
from evaluation import data,drive,grid


def main(folder=None):
    m = Reduced()
    u = drive(data(folder)[0])
    p = grid('hx')[0]
    result = []
    for n in (1000,2000,4000):
        raw = np.resize(u,n)
        cost = np.ones(n)
        def work(v,k):
            a = m.solve(v,p,k)
            a.reverse(cost)
            return a
        def audit(a):
            z = a.out[:,5]
            return dict(min_mass=z.min(),subnormal_tail_steps=int(np.sum(z<np.finfo(float).tiny)))
        original = {str(k):audit(m.solve(raw,p,k)) for k in (n,240)}
        v = .5*raw
        control = {str(k):audit(m.solve(v,p,k)) for k in (n,240)}
        assert all(z['subnormal_tail_steps']==0 for z in control.values())
        rows=[]
        for i in range(5):
            full,fast = ((n,240),(240,n))[i%2]
            timing = {}
            for k in (full,fast):
                _,timing[k] = timed(lambda:work(v,k))
            rows.append(np.stack([timing[n],timing[240]]))
        a = np.stack(rows)
        result.append(dict(N=n,unaltered=original,half_amplitude=control,
                      medians_ms=np.median(a,axis=0).tolist(),ratios=np.median(a[:,0]/a[:,1],axis=0).tolist(),
                      samples_ms=a.tolist()))
    return dict(order='rows full and K240, columns process CPU and elapsed',results=result)


if __name__=='__main__':
    print(json.dumps(main(*sys.argv[1:]),indent=2,allow_nan=False))
