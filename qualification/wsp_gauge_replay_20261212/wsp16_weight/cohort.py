"""Prepare a fresh target sweep and a separate weight-only opening directory."""
import os, sys
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
sys.dont_write_bytecode=True
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json, hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
REPO=Path(os.environ.get('RESEARCH_ROOT',HERE.parent)).resolve()
OUT=Path(os.environ['STUDY_DIR']).resolve()
sys.path.insert(0,str(REPO/'lit_extension'))
import transfer as tr
SEEDS=[116913,113543,292917,402141]
CLEAN=SEEDS+[208613+3001*i for i in range(16)]
RATES=[1,5,20]
DATASETS=('mnist','fashion')
IMG=REPO/'lit_data'

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path, obj):
    Path(path).write_text(json.dumps(obj,indent=1,sort_keys=True,allow_nan=False)+'\n')
def anonymous(model,seed):
    a,b,w,c=[u.astype(float) for u in model]
    rng=np.random.default_rng(seed)
    out=rng.permutation(10)
    order=rng.permutation(32)
    scale=np.exp2(rng.integers(-5,6,size=32))
    # Changing the baseline of every output by the same affine function
    # preserves log odds but alters every raw weight row.
    common=rng.uniform(-.7,.7,size=32)
    intercept=rng.uniform(-1.,1.)
    arrays={'A':a[order]*scale[:,None], 'b':b[order]*scale,
            'W':(w[out][:,order]+common)/scale, 'c':c[out]+intercept}
    return arrays,out
def jobs():
    # Split the ten targets between workers to bound the duration of any one job.
    specs=[]
    for ds in DATASETS:
        for seed in SEEDS:
            for rate in RATES:
                specs.append((ds,seed,rate,list(range(10))))
        for seed in CLEAN:
            specs.append((ds,seed,100,[-1]))
    return specs
def worker(job):
    ds,seed,rate,targets=job
    x,y,base,_,_,v=tr.parts(IMG,ds)
    result=[]
    for target in targets:
        trn=np.concatenate([u[:round(rate*len(u)/100)] if j==target else u for j,u in enumerate(base)])
        vals,epoch=tr.train(seed,x[trn],y[trn],(x[v],y[v]))
        key=hashlib.sha256(f'WSP16.9/{ds}/{seed}/{rate}/{target}'.encode()).hexdigest()[:18]
        raw=OUT/'closed'/(key+'.npz')
        anon=OUT/'open'/(key+'.npz')
        np.savez(raw,A=vals[0],b=vals[1],W=vals[2],c=vals[3])
        arrays,out=anonymous(vals,int(key,16))
        np.savez(anon,**arrays)
        result.append({'key':key,'dataset':ds,'seed':seed,'target':target,
                       'hidden_target':int(np.argsort(out)[target]) if target>=0 else -1,
                       'keep':rate,'n_train':len(trn),'epoch':epoch,'permutation':out.tolist(),
                       'raw_sha256':digest(raw),'masked_sha256':digest(anon)})
    return result
def main():
    tr.verify(IMG)
    for folder in ('open','closed'):(OUT/folder).mkdir(parents=True,exist_ok=False)
    rows=[]
    with ProcessPoolExecutor(max_workers=int(os.environ.get('FIT_WORKERS','2'))) as p:
        for run in p.map(worker,jobs()):
            rows+=run
            print('trained',len(rows),flush=True)
    assert len({r['key'] for r in rows})==len(rows)==280
    save(OUT/'closed'/'design.json',rows)
    save(OUT/'cohort.json',{'num_models':len(rows),'target_sweep_seeds':SEEDS,'clean_seeds':CLEAN,
        'counts':{str(u):sum(r['keep']==u for r in rows) for u in (1,5,20,100)},
        'cohort_py':digest(__file__),'train_py':digest(REPO/'lit_extension'/'transfer.py'),
        'closed_design':digest(OUT/'closed'/'design.json')})
if __name__=='__main__':main()
