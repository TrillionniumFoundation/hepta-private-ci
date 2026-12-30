"""Prepare anonymized two-layer classifiers, with no images or labels."""
from pathlib import Path as P
import json,numpy as np,hashlib
import sys
D=P(__file__).resolve().parent
fresh='--new' in sys.argv
root=D/'new' if fresh else D
models=D/'new_models' if fresh else D.parent/'lit_fresh'
folder=root/'open';folder.mkdir(parents=True,exist_ok=True)
rng=np.random.default_rng(8952910 if fresh else 8952909)
key={}
for src in sorted(models.glob('*.npz')):
 with np.load(src,allow_pickle=False)as f:
  a,b,w,c=[f[k].astype(float) for k in ['a','b','source','bias']]
 id=rng.bytes(8).hex();hidden=rng.permutation(32);out=rng.permutation(10)
 s=2.**rng.integers(-5,6,size=32)
 target=int(src.stem.split('_')[-1]);f=folder/(id+'.npz')
 np.savez(f,A=a[hidden]*s[:,None],b=b[hidden]*s,W=w[out][:,hidden]/s,c=c[out])
 key[id]=dict(case=src.stem,sha=hashlib.sha256(f.read_bytes()).hexdigest(),target=int(np.where(out==target)[0][0])if target>=0 else -1,cols=out.tolist())
assert len(key)==21
(root/'key.json').write_text(json.dumps(key,sort_keys=True))
print(hashlib.sha256((root/'key.json').read_bytes()).hexdigest())
