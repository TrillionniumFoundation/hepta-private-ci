"""Reproducible two-entry copy-on-write child of the original HCSN fast primitive."""
from pathlib import Path
import json,hashlib,sys,base64
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_origin as o
from hcsn.leased_stem_20261230.model import Stem
PIN='b2e5bdf69d22b41e42096befbd30e651df3a7a994190ab19d62104f39ba90c25'
KEY='blocks.0.time.bias'
def child(raw):
    c=o.load_cells()['fast']
    assert c.identity==PIN
    core=dict(c.core);v=core[KEY].copy()
    v[:2]=np.float32(raw)
    assert v[2:].tobytes()==core[KEY][2:].tobytes()
    core[KEY]=v
    d=Stem(c.config,core,c.readout,c.rates,c.memory_weights,encoder=c.encoder,backend=c.backend,
                   parent=c.identity,contract=c.contract,exact_receipt=c.exact_receipt)
    assert d.identity!=c.identity
    q=Stem.loads(d.dumps())
    assert q.identity==d.identity and q.parent==PIN
    try:q.validate_state(c.initial())
    except ValueError:pass
    else:raise ValueError('stale state accepted')
    return q
def table(cell):
    W=cell.core;by=[]
    for s in (-1.,0.,1.):
        v=np.array([s,1.,0.,0.])/np.sqrt((s*s+1)/4+cell.config.rms_eps)
        f=o.affine_coefficients(W['blocks.0.drive.weight']@v,W[KEY].astype(float),.02,1.)
        by.append(np.stack([f[k] for k in ('db','g','rb','da','ra')]))
    return np.stack(by)[:,:,:2].tolist()
if __name__=='__main__':
    c=o.load_cells()['fast']
    pts=[k/32 for k in (-5,-4,-3,-2,-1,0,1,2,3,4,5,6)]
    orig=table(c)
    assert orig==json.loads((HERE/'r4_affine.json').read_bytes())[0]
    z=dict(before=c.core[KEY].tolist(),rows=[dict(bias=p,coeff=table(child(p)))for p in pts])
    print(json.dumps(z,indent=1,sort_keys=True))
