"""Additional NumPy-only positive test with artificial chapter contents and real PCG64."""
from pathlib import Path
import json
import runpy
import numpy as np

p=Path(__file__).resolve().parent
r=runpy.run_path(str(p/"run442.py"))
windows=r["Windows"]()
windows.random=np.random.default_rng(102931)
other=np.random.default_rng(102931)
ends=np.cumsum(np.array(r['SIZES'][:8])-64)
data={j+1:((np.arange(n,dtype=np.uint32)*17+j*3)%256).astype('uint8') for j,n in enumerate(r['SIZES'][:8])}
for i in range(400):
    pos=windows.integers(int(ends[-1]),size=8)
    truth=other.integers(int(ends[-1]),size=8)
    r['need'](np.array_equal(pos,truth),'returned positions')
    ch=np.searchsorted(ends,truth,side='right')
    off=truth-np.r_[0,ends[:-1]][ch]
    rows=np.stack([data[j+1][a:a+65] for j,a in zip(ch,off)]).astype('int64')
    r['match'](rows[:,:-1],rows[:,1:],windows.current,data)
r['need'](other.bit_generator.state==windows.random.bit_generator.state,'same final RNG')
report=windows.record()
ref=json.loads((p/'reference442.json').read_bytes())
r['need'](report==dict(ref['expected_windows'],same_stream=True),'same P435 addresses')
print(json.dumps(dict(numpy=np.__version__,synthetic=True,steps=400,windows_checked=len(windows.pos),
                      same_rng_state=True,same_projected_addresses=True,training_executed=False),
                 sort_keys=True,indent=2))
