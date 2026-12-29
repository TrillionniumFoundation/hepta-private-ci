import sys,json
from pathlib import Path
import torch
from edit_trial import data,features,head,h
from edit_solve import stats,fold,matrices
repo,private,image,corpus=map(Path,sys.argv[1:])
h.setup(repo,private,image)
xs,_,_=data(corpus)
runs={}
for seed in h.spec["seeds"]:
 m,_=h.io.load_baseline(h.layers,h.baseline_dir,seed,h.spec)
 w=head(m)
 parts=[stats(*features(m,x)[0],w) for x in xs]
 tests=[]
 for omit in (-1,0,1,2,3):
  a,c=matrices(fold([v for j,v in enumerate(parts) if j!=omit]))
  tests.append([omit,int((a!=a.T).sum()),float((a-a.T).abs().max()),float(torch.linalg.eigvalsh((a+a.T)/2)[0]),float(a.abs().max()),bool(torch.isfinite(c).all())])
 runs[seed]=tests
print(json.dumps(runs,sort_keys=True,separators=(",",":"),allow_nan=False))