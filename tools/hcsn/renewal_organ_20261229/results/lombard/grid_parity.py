"""Cross-check batch states against the original leased artifact and its HIA v9 adapter."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
from grid_stem import ARTIFACT,load_core,run
def check(src,build):
    sys.path.insert(0,str(Path(src).resolve()))
    from tools.hcsn.leased_stem_20261230.model import Stem
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
    p=Path(src)/'tools/hcsn/leased_stem_20261230'/ARTIFACT
    w=load_core(p)
    m=Stem.loads(p.read_bytes())
    native=NativeAffineStep(build)
    rng=np.random.Generator(np.random.PCG64(9715184))
    x=rng.uniform(-1.,1.,(24,12,32))
    x[0]=0.;x[1]=1.;x[2]=-1.;x[3]=np.sign(x[3]);x[:,:,0]=0.
    dt=rng.uniform(.003,.05,(24,12));dt[0]=0.;dt[1]=1.;dt[2]=.1
    errors=np.zeros(4);checks=0;trace=[]
    z=run(w,x,dt,trace=trace)
    for i in range(len(x)):
        q=m.initial()
        for j,(b,a,mem,h)in enumerate(trace):
            _,q,f=m.step(x[i,j],q,elapsed=float(dt[i,j]),native=native)
            assert q.receipt==0 and f[-3:].tolist()==[0.,1.,1.]
            vals=[b[i]-q.boundary,a[i]-q.ready,mem[i]-q.memory,z[i,j]-f[:68]]
            errors=np.maximum(errors,[np.max(abs(t))for t in vals])
            checks+=sum(t.size for t in vals)
    assert np.max(errors)<1.e-11
    return dict(model=m.identity,hia=native.receipt['source_sha256'],native_calls=native.calls,
        scalar_comparisons=checks,max_abs_error=dict(zip(('boundary','ready','memory','tap'),errors.tolist())),
        events=int(x.shape[0]*x.shape[1]),samples=len(x))
if __name__=='__main__':print(json.dumps(check(*sys.argv[1:]),sort_keys=True,indent=1))
