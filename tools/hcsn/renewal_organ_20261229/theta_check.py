from pathlib import Path
import json,math,sys,hashlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_theta import load,check,S,A,sha
def run(repository):
    sys.path.insert(0,str(repository))
    import memory
    from scipy.special import erfcx
    pinned=sha(Path(memory.__file__).read_bytes())
    grid=memory.from_tolerance(1e-6,rho=.5)
    times=np.arange(4097)
    k=grid.kernel(times)
    ref=erfcx(.5*np.sqrt(times))
    v=load()
    raw=(np.exp(-times[:-1,None]*grid.rates)*(grid.weights*-np.expm1(-grid.rates))).sum(axis=1)/2
    raw[0]+=.5
    check(np.array_equal(v,np.rint(raw*S).astype('<i8')),'repo')
    impulse=(ref[:-1]-ref[1:])/2
    impulse[0]+=.5
    dist=abs(v/S-impulse)
    # No reliance on cancellation in a convolution or a data-dependent condition number.
    eps=grid.uniform_error_bound
    analytic=min(1.,eps*len(v)+len(v)/(2*S))
    bound=3*analytic+1/A
    check(3*A*int(v.sum())+(1<<61)+(1<<37)<(1<<63),'headroom')
    return dict(source=sha(Path(__file__).read_bytes()),grid=pinned,modes=grid.size,taps=len(v),
                mass=int(v.sum()),integer_identity=sha(v.tobytes()),maximum_grid_error=float(abs(k-ref).max()),
                reference_tap_l1=float(dist.sum()),real_kernel_bound=eps,tap_bound_no_f64_roundoff=analytic,
                output_bound_no_f64_roundoff=bound,actual_tap_reference_estimate=3*float(dist.sum())+1/A)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
