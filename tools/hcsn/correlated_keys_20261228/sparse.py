"""Post-hoc: exploit a guaranteed private coordinate to avoid a dense dual write."""
import argparse
import json
from pathlib import Path
from time import monotonic
import numpy as np

from .experiment import Physical,Reader,SIZES,DRIVE


def sparse_update(u,k,j,value):
    # Public block is deliberately untouched. X[j,j] is 1/2.
    step = 2*(value-u@k)
    u[:,j] += step
    return float(step@step)


def run(models,base,size):
    start = monotonic()
    with np.load(base/(size+'.npz'),allow_pickle=False) as z:
        x = z['x'].astype(float)
        hot,cold = z['order'][:64],z['order'][64:]
        a,b = z['source'].astype(float),z['revised'].astype(float)
        original = z['first']
        reference = z['dual']
    n = len(x)
    np.testing.assert_array_equal(x[:,:n],.5*np.eye(n))
    results = []
    with Reader(models/size) as m:
        circuit = Physical(m,x)
        u = original.copy()
        for i in range(16):
            target = a if i%2 else b
            energy = 0.
            for j in hot:
                energy += sparse_update(u,x[j],j,target[j])
            pred,peak = circuit.evaluate(u)
            truth = np.searchsorted(DRIVE,target)
            wrong = (pred!=truth).any(axis=1)
            results.append(dict(phase=i,write_energy=energy,peak_drive=peak,
                                changed_scalars=int((u!=original).sum()),
                                cold_errors=int(wrong[cold].sum()),hot_errors=int(wrong[hot].sum()),
                                differences_with_minimum=int((pred!=reference[i]).sum()),
                                peak_response_error=float(abs(x@u.T-target).max())))
        np.testing.assert_array_equal(u[:,n:],original[:,n:])
        return dict(size=size,seconds=monotonic()-start,stages=results,field_updates=64*16,
                    independent_weight_writes_per_edit=4,extra_dual_directions_stored=0,
                    final_shared_delta=float(abs(u[:,n:]-original[:,n:]).max()))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('models',type=Path)
    p.add_argument('base',type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    for s in a.sizes:
        print(json.dumps(run(a.models,a.base,s),allow_nan=False),flush=True)
