"""Anonymous inputs -> decisions -> validation -> separate scoring."""
import os,sys
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[k]='1'
sys.dont_write_bytecode=True
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'lit_extension'))
from transfer import parts,verify,hsh
from public_repair import gate,score,save_csv
import numpy as np
from collections import defaultdict
from planner import diagnose,labels,proposals
import hashlib,json

PANELS=5
N=20
FOLDS=5
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=1)+'\n')
def local_hash():
    return {p.name:digest(p) for p in (HERE/'planner.py',HERE/'blind.py')}

def prepare(root,folder,w):
    rng=np.random.default_rng(202612131)
    check=json.loads((HERE.parent/'lit_extension/results/selected.json').read_text())
    source={r['case']:r['model_hash'] for r in check['rows']}
    key={}
    (w/'open').mkdir(exist_ok=True,parents=True)
    (w/'closed').mkdir(exist_ok=True,parents=True)
    for ds in ['mnist','fashion']:
        x,y,_,hold,*_=parts(root,ds)
        by=np.stack([rng.permutation(hold[y[hold]==k]) for k in range(10)])
        groups=[by[:,i*N:(i+1)*N].ravel() for i in range(PANELS)]
        val=by[:,100:300].ravel()
        test=by[:,300:].ravel()
        assert np.array_equal(np.sort(np.concatenate(groups+[val,test])),np.sort(hold))
        for case,hs in source.items():
            if not case.startswith(ds+'_'):
                continue
            target=int(case.split('_')[-1])
            anon=rng.bytes(10).hex()
            with np.load(folder/(case+'.npz'),allow_pickle=False) as z:
                model=[z[k] for k in ('a','b','source','bias')]
            assert hsh(model)==hs
            cols=rng.permutation(10)
            inv=np.argsort(cols)
            a,b,f,d=[u.astype(float) for u in model]
            f,d=f[cols],d[cols]
            perm=rng.permutation(32)
            scale=2.**rng.integers(-4,5,size=32)
            key[anon]=dict(case=case,ds=ds,source=hs,
                          truth=int(inv[target]) if target>=0 else -1,permutation=cols.tolist())
            def represent(idx):
                return np.maximum(0.,(x[idx].astype(float)/255.)@a.T+b),inv[y[idx]]
            pool=[represent(rng.permutation(g)) for g in groups]
            sub,lab=represent(val)
            final,truth=represent(test)
            np.savez(w/'open'/(anon+'.npz'),a=a,b=b,w=f,d=d,order=perm,scale=scale,
                     h=np.stack([g[0] for g in pool]),y=np.stack([g[1] for g in pool]),
                     random=rng.integers(0,10,size=PANELS))
            np.savez(w/'closed'/(anon+'_val.npz'),h=sub,y=lab)
            np.savez(w/'closed'/(anon+'_test.npz'),h=final,y=truth)
    assert len(key)==21
    save(w/'closed/key.json',key)

def bundle(p,form):
    a,b,w,d=[p[k] for k in ('a','b','w','d')]
    if form=='base':
        return (a,b,w,d),p['h']
    idx,s=p['order'],p['scale']
    return (a[idx]*s[:,None],b[idx]*s,w[:,idx]/s,d),p['h'][:,:,idx]*s

def solve(opendir,out):
    decisions=[]
    small=[]
    for path in sorted(opendir.glob('*.npz')):
        with np.load(path,allow_pickle=False) as p:
            for rep in ('base','rescaled'):
                model,h=bundle(p,rep)
                for j,(x,y) in enumerate(zip(h,p['y'])):
                    choices,ev=diagnose(model,x,y,p['random'][j])
                    decisions.append(dict(id=path.stem,panel=j,form=rep,**ev,**choices))
                    if rep=='base':
                        for n in (1,2,5,10,20):
                            ids=np.concatenate([np.flatnonzero(y==k)[:n] for k in range(10)])
                            choices,_=labels(x[ids]@model[2].T+model[3],y[ids])
                            small.append(dict(id=path.stem,panel=j,n=n,**choices))
    save_csv(out/'blind_choices.csv',decisions)
    save_csv(out/'reduced_choices.csv',small)
    stamp={'programs':local_hash(),'decisions':digest(out/'blind_choices.csv'),
           'reduced':digest(out/'reduced_choices.csv')}
    save(out/'diagnosis_seal.json',stamp)
    print(stamp)

def read(path):
    import csv
    return list(csv.DictReader(path.open()))

def select(work,out):
    lock=json.loads((out/'diagnosis_seal.json').read_text())
    assert lock['programs']==local_hash() and lock['decisions']==digest(out/'blind_choices.csv')
    cases=json.loads((work/'closed/key.json').read_text())
    decisions=read(out/'blind_choices.csv')
    diag=list(decisions[0])[list(decisions[0]).index('always_recall'):]
    log=[]
    patches=[]
    for case,truth in sorted(cases.items()):
        with np.load(work/'open'/(case+'.npz'),allow_pickle=False) as p, \
             np.load(work/'closed'/(case+'_val.npz'),allow_pickle=False) as val:
            idx,s=p['order'],p['scale']
            vf,vy=val['h'],val['y']
            scores=vf@p['w'].T+p['d']
            old=score(vy,scores.argmax(1)==vy)
            for form in ('base','rescaled'):
                model,pools=bundle(p,form)
                for dec in (d for d in decisions if d['id']==case and d['form']==form):
                    j=int(dec['panel'])
                    h,y=pools[j],p['y'][j]
                    orders={m:int(dec[m]) for m in diag}
                    orders['oracle']=truth['truth']
                    orders['abstain']=-1
                    for norm in [True,False]:
                        if not norm:
                            active={'oracle':orders['oracle'],'direction':orders['direction']}
                        else:
                            active=orders
                        result={}
                        for row in set(active.values()):
                            best=None
                            take=('',np.zeros(32),0.,0.)
                            for name,u in proposals(h,y,*model[2:],row,norm):
                                # Convert candidate to the canonical coordinate system.
                                delta=u if form=='base' else (u*s)[np.argsort(idx)]
                                cand=scores.copy()
                                cand[:,row]+=vf@delta
                                rec=score(vy,cand.argmax(1)==vy)
                                nk=(round(float(rec.mean()),14),-float(np.linalg.norm(delta)))
                                if gate(old,rec) and (best is None or nk>best):
                                    best=nk
                                    take=(name,delta,100*float((rec-old).mean()),100*float((old-rec).max()))
                            result[row]=take
                        for method,row in active.items():
                            name,delta,gain,debit=result[row]
                            log.append(dict(id=case,panel=j,form=form,normalized=int(norm),
                                  diagnostic=method,predicted=row,selected=name,val_gain=gain,val_loss=debit,
                                  calls=9 if row>=0 else 0,patch=hsh([delta])))
                            patches.append(delta)
    save_csv(out/'selected.csv',log)
    np.save(work/'patches.npy',np.array(patches),allow_pickle=False)
    record=dict(programs=local_hash(),diagnosis=digest(out/'diagnosis_seal.json'),
                selected=digest(out/'selected.csv'),patches=digest(work/'patches.npy'))
    save(out/'selection_seal.json',record)
    print(record)
    
def evaluate(work,out):
    record=json.loads((out/'selection_seal.json').read_text())
    assert record['programs']==local_hash()
    assert record['diagnosis']==digest(out/'diagnosis_seal.json')
    assert record['selected']==digest(out/'selected.csv')
    assert record['patches']==digest(work/'patches.npy')
    cases=json.loads((work/'closed/key.json').read_text())
    save(out/'revealed_keys.json',cases)
    loc=read(out/'selected.csv')
    patches=np.load(work/'patches.npy',allow_pickle=False)
    details=[]
    for case,meta in sorted(cases.items()):
        with np.load(work/'open'/(case+'.npz'),allow_pickle=False) as p, \
             np.load(work/'closed'/(case+'_test.npz'),allow_pickle=False) as t:
            test,ty=t['h'],t['y']
            raw=test@p['w'].T+p['d']
            old=score(ty,raw.argmax(1)==ty)
            model,_=bundle(p,'rescaled')
            rz=(test[:,p['order']]*p['scale'])@model[2].T+model[3]
            assert np.max(np.abs(rz-raw))<1e-10
            for k,entry in enumerate(loc):
                if entry['id']!=case:continue
                delta=patches[k]
                assert hsh([delta])==entry['patch']
                row=int(entry['predicted'])
                z=raw.copy()
                if row>=0:z[:,row]+=test@delta
                rec=score(ty,z.argmax(1)==ty)
                details.append(dict(**entry,truth=meta['truth'],source_name=meta['case'],
                      baseline=100*old.mean(),accuracy=100*rec.mean(),gain=100*(rec-old).mean(),
                      loss=max(0,100*(old-rec).max()),success=gate(old,rec)))
    save_csv(out/'outcomes.csv',details)
    assert len(details)==len(loc)==len(patches)
    print('Evaluated',len(loc),'sealed rows')
    
if __name__=='__main__':
    out=HERE/'results'
    out.mkdir(exist_ok=True)
    w=Path(sys.argv[2])
    if sys.argv[1]=='prepare':prepare(verify(sys.argv[3]),Path(sys.argv[4]),w)
    if sys.argv[1]=='solve':solve(w/'open',out)
    if sys.argv[1]=='select':select(w,out)
    if sys.argv[1]=='evaluate':evaluate(w,out)
