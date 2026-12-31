"""Optional incoming-event convention. No monkeypatch, no migration of old DBs."""
import numpy as np

POLICY='hepta-research.external-elapsed.f64.nonnegative.v1'

def canonical_elapsed(elapsed):
    """Reject invalid values before narrowing; collapse signed zero, preserve positive time."""
    if type(elapsed) in (int,float):
        source=elapsed
    elif isinstance(elapsed,np.generic) and elapsed.dtype.kind in 'iuf':
        source=(np.longdouble(elapsed) if elapsed.dtype.kind=='f' else int(elapsed))
    else:
        raise ValueError('elapsed must be a real scalar')
    if not (0 <= source <= 1_000_000):
        raise ValueError('out of profile before rounding')
    dt=float(elapsed)
    if dt==0:
        if elapsed!=0:raise ValueError('positive elapsed underflows binary64')
        return 0.0
    return dt

def event_step(owner,session,sequence,inputs,*,elapsed=1.):
    return owner.step(session,sequence,inputs,elapsed=canonical_elapsed(elapsed))

def model_step(model,inputs,state=None,*,elapsed=1.,native=None):
    return model.step(inputs,state,elapsed=canonical_elapsed(elapsed),native=native)
