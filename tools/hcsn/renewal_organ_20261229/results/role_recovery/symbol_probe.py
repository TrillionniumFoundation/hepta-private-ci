"""Compare identical synthetic packets across two independent rebuilds."""
from pathlib import Path
import numpy as np
import sys, json
from hashlib import sha256
R=Path.cwd()
d=R/'role_time_exact'
sys.path.insert(0,str(d))
import role_stream as rs
rs.verify()
# Small deterministic stress table covers each amplitude at every position.
flat=np.arange(56)[None,:]
z=np.arange(32)[:,None]
grid=(z*(1+2*(flat%5))+7*flat)%32
assert grid.shape==(32,56) and all(np.unique(grid[:,i]).size==32 for i in range(56))
rng=np.random.default_rng(1229)
extra=rng.integers(32,size=(8,56),dtype='i8')
words=np.vstack((grid,extra)).tolist()
stats={}
for name in ('role_time_exact','role_rebuilt'):
    engine=rs.cell.h.CarryAssembly()
    with np.load(R/name/'stable_clock.npz',allow_pickle=False) as z:
        p={k:z[k] for k in z.files}
    output,receipt=rs.clock.propagate(p,engine,np.array(words,dtype='<i8').reshape(-1,28).tolist(),rs.ints.run_local)
    actual=np.array(output,dtype='<i8').reshape(-1,56)
    delta=actual-np.array(words)
    stats[name]=dict(rows=len(words),per_position_levels=32,independent_random=8,
              errors=int((delta!=0).sum()),receipt=receipt,h_calls=engine.calls)
    print(name,stats[name],flush=True)
    assert np.array_equal(actual,np.asarray(words))
stats['same_receipt']=stats['role_time_exact']['receipt']==stats['role_rebuilt']['receipt']
(R/'symbol_probe.json').write_text(json.dumps(stats,indent=1,sort_keys=True)+'\n')
