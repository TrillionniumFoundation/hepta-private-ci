"""Compile a pair of independently gated unit pulses into a distance basis."""
import sys,json,hashlib
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from stem import recurrent

def compile_field():
    x=np.zeros((2,129,1))
    x[1,0,0]=1
    y,n=recurrent(x,backend='hia48',dt=.27)
    z=y[1]-y[0]
    # Relative to the same clock and no pulse. There is no superposition assumption on the ODE.
    if not np.isfinite(z).all() or z[0].min()<=0:raise ArithmeticError()
    w=z/z.max(0)
    fast=np.mean(w[:,:2],axis=1)
    slow=w[:,2]
    full=.625*fast+.375*slow
    basis=np.rint(4096*np.stack((full,fast,slow))).astype('i4')
    return dict(min_response=z.min(0).tolist(),order=['flow','fast','theta'],duration=.27,hCalls=n,scale=4096,basis=basis.tolist(),
        model={k:hashlib.sha256((HERE.parent/k).read_bytes()).hexdigest() for k in ('hia_theta.py','stem.py')})

if __name__=='__main__':
    print(json.dumps(compile_field(),sort_keys=True,indent=1))
