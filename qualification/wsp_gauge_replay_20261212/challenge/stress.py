"""Fixed-program localization and retention when healthy or same-seed references are missing."""
import os,sys
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'): os.environ[k]='1'
import csv,json,hashlib,importlib.util
from pathlib import Path as P
D=P(__file__).resolve().parent
sys.path.insert(0,str(D/'plan'))
sys.path.insert(0,str(D.parent/'lit_extension'))
from transfer import hsh,save_csv,gate,score,images
import numpy as np
import solve
def prepare():
    # Names, output identities, hidden order and activation scales all change.
    rng=np.random.default_rng(73312895)
    key={}
    directory=D/'unseen'
    folder=D/'masked';folder.mkdir(exist_ok=True)
    for rec in json.loads((directory/'log.json').read_text()):
        g=np.load(directory/rec['filename'])
        a,b,w,c=[g[k]for k in ('a','b','source','bias')]
        assert hsh([a,b,w,c])==rec['sha']
        a,b,w,c=[t.astype(float)for t in (a,b,w,c)]
        id=rng.bytes(9).hex();perm=rng.permutation(32);cols=rng.permutation(10)
        s=2.**rng.integers(-5,6,size=32)
        np.savez(folder/(id+'.npz'),A=a[perm]*s[:,None],b=b[perm]*s,W=w[cols][:,perm]/s,c=c[cols])
        ds,seed,target,r=P(rec['filename']).stem.split('_')
        key[id]=dict(rate=int(r) if int(target)>=0 else 0,target=int(np.argsort(cols)[int(target)]) if int(target)>=0 else -1,
                     ds=ds,seed=seed,cols=cols.tolist(),case=rec['filename'])
    return key
def run():
    orig=D/'plan/solve.py'
    assert hashlib.sha256(orig.read_bytes()).hexdigest()=='21462158c3451c9222974c3d33465bbb1a73ca424aaa397794652ba43c3b6566'
    key=prepare()
    models=[solve.Model(p) for p in sorted((D/'masked').glob('*.npz'))]
    assert len(models)==51
    zero=[m for m in models if key[m.name]['rate']==0]
    module_path=D/'noref/solve.py'
    spec=importlib.util.spec_from_file_location("secondary",module_path)
    nr=importlib.util.module_from_spec(spec);spec.loader.exec_module(nr)
    plans=[]
    for r in (1,5,20):
        impaired=[m for m in models if key[m.name]['rate']==r]
        batch=sorted(impaired+zero,key=lambda m:m.name)
        assert len(batch)==21
        for name,parts,program in [('with_healthy',[batch],solve.solve),('omit_healthy',[impaired],solve.solve),
                                   ('siblings',[impaired],nr.solve),('isolated',[[m]for m in batch],nr.solve)]:
            for b in parts:
                res=program(b);assert set(res)=={m.name for m in b}
                for m in b:
                    plans.append(dict(id=m.name,rate=r,mode=name,**res[m.name]))
    artifact=D/'stress_plans.json'
    artifact.write_text(json.dumps(plans,sort_keys=True,allow_nan=False))
    sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
    print('fixed',sha(orig),sha(module_path),sha(artifact),flush=True)
    records=[];totals=[]
    for ds in ('mnist','fashion'):
        x,y=images(D.parent/'lit_data'/ds,'t10k');x=x.astype(float)/255.
        for id,info in key.items():
            if info['ds']!=ds:continue
            g=np.load(D/'masked'/(id+'.npz'));A,b,W,c=[g[k]for k in ('A','b','W','c')]
            truth=info['target'];yy=np.argsort(info['cols'])[y]
            h=np.maximum(0.,x@A.T+b);base=h@W.T+c;initial=score(y,base.argmax(1)==yy)
            for entry in plans:
                if entry['id']!=id:continue
                row=entry['row'];assert -1<=row<10
                final=base.copy()
                if row>=0:
                    patch=np.asarray(entry['W']);assert patch.shape==(32,)
                    final[:,row]=h@patch+entry['c']
                    assert np.isfinite(final).all()
                end=score(y,final.argmax(1)==yy)
                records.append(dict(case=info['case'],method=entry['mode'],rate=entry['rate'],truth=truth,row=row,gain_pp=100*(end-initial).mean(),
                                    success=int(gate(initial,end)),worst_drop=100*max(0.,(initial-end).max())))
    out=D/'results'
    for rate in (1,5,20):
        for method in ('with_healthy','omit_healthy','siblings','isolated'):
            z=[q for q in records if q['method']==method and q['rate']==rate]
            d=[q for q in z if q['truth']>=0];h=[q for q in z if q['truth']<0]
            assert len(d)==15
            totals.append(dict(rate=rate,method=method,correct=sum(q['truth']==q['row']for q in d),wrong=sum(q['row']>=0 and q['row']!=q['truth'] for q in d),
                               abstain=sum(q['row']<0 for q in d),gain_pp=np.mean([q['gain_pp']for q in d]),success=sum(q['success']for q in d),
                               healthy=len(h),false_alarm=sum(q['row']>=0 for q in h),worst_drop=max(q['worst_drop']for q in z)))
    save_csv(out/'stress.csv',records);save_csv(out/'stress_totals.csv',totals)
if __name__=='__main__':run()
