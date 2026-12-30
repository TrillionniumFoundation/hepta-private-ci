"""Post-diagnosis external-seed test with varying class frequency. Source training sees training split only."""
from pathlib import Path as P
import os,sys,json,hashlib
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
D=P(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'lit_extension'))
import transfer as tr
import numpy as np
from concurrent.futures import ProcessPoolExecutor
SEEDS=(107,208,309);TARGETS={'mnist':(4,6),'fashion':(3,5,7)}
def train_group(job):
    ds,seed=job
    x,y,base,_,_,v=tr.parts(D.parent/'lit_data',ds)
    temp=D/'unseen'
    rows=[]
    for r in (1,5,20):
        for target in list(TARGETS[ds])+([-1] if r==1 else []):
            ix=np.concatenate([a[:round(.01*r*len(a))] if k==target else a for k,a in enumerate(base)])
            params,epoch=tr.train(seed,x[ix],y[ix],(x[v],y[v]))
            a,b,w,c=params
            dest=temp/f'{ds}_{seed}_{target}_{r}.npz'
            np.savez(dest,a=a,b=b,source=w,bias=c)
            rows.append(dict(filename=dest.name,sha=tr.hsh(params),n=len(ix),epoch=epoch))
    return rows
if __name__=='__main__':
    tr.verify(D.parent/'lit_data')
    out=D/'unseen';out.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=2)as pool:
        log=[r for group in pool.map(train_group,[(ds,seed)for ds in TARGETS for seed in SEEDS]) for r in group]
    assert len(log)==51
    (out/'log.json').write_text(json.dumps(log,indent=2))
    print('Trained 51 networks, 45 deficient, 6 healthy.')
