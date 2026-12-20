"""Standalone replay of the retained earlier array slice and local randomized timings."""
from pathlib import Path
import json,lzma,statistics,tempfile
import numpy as np
from kernels import sha,compile_c,vectorized,root
from local import bounds
raw=lzma.decompress((root/'PREVIOUS.bin.xz').read_bytes())
assert len(raw)==264192 and sha(raw)=='5aafba991c69565e745ce13f687e9541ce2582925d609f8379585ce2567b39ca'
A=np.frombuffer(raw[:256*81*8],dtype='<f8').reshape(256,9,9)
X=np.frombuffer(raw[256*81*8:256*102*8],dtype='<f8').reshape(256,3,7)
Y=np.frombuffer(raw[256*102*8:],dtype='<f8').reshape(256,3,9)
obs=json.loads((root/'LOCAL.json').read_bytes())
assert obs['source']==sha((root/'local.py').read_bytes())
assert sha((root/'LOCAL.json').read_bytes())==json.loads((root/'PROTOCOL.json').read_bytes())['prior_sha256']
with tempfile.TemporaryDirectory() as tmp:
    C,env=compile_c(tmp)
    assert env['kernel_sha256']==obs['kernel'] and env['flags']==obs['flags']
    checks=dict(direct=C(A,X),dense=C(A,X,2),basis=C(A,X,1),native=Y,numpy=vectorized(A,X))
    changed={k:int(np.count_nonzero(t.view('<u8')!=checks['direct'].view('<u8'))) for k,t in checks.items()}
    assert changed==obs['changed_vs_direct']
    assert bounds(A,X,checks)==obs['verified_observed']
timing=obs['timing']
ts=timing['times_ns']
assert len(ts)==timing['iterations']==41 and timing['inner']==8
for k in ('0','1','2'):
    assert all(t[k]>0 for t in ts)
    assert timing['median_ns_per_row'][k]==statistics.median(t[k] for t in ts)/(256*8)
    if k!='0':
        assert timing['wins'][k]==sum(t[k]>t['0'] for t in ts)
        assert timing['median_ratios'][k]==statistics.median(t[k]/t['0'] for t in ts)
print('checked degree-24 C, NumPy, integer reference and first timing summaries')
