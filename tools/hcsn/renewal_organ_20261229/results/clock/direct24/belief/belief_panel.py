"""Blind replay of full and reduced belief extensions, observational controls and ablations."""
import numpy as np
import json,hashlib
from pathlib import Path
from r2_assign import m,open_fields,save,sha,draw,initial,trace,need,families
from budget_panel import guarded
import r2_panel as stat
SEED=672105391388
N=131072
CHUNK=2048
ARMS=('pair','parts','mass','blind12','blind2','high')
TESTS=6*2*len(ARMS)*3
FIXED=['cc0bb7abd92a305e7bf100e1769cf27d383dfa3369017c4b57f34934deaa6b12',
       '5d46efe5ae981e38c4a9892ebd68480f176319ae655de0c16bab1873ebc470d8']

def read(full,sub):
    v=[]
    for f,h in zip([full,sub],FIXED):
        b=f.read_bytes()
        need(sha(b)==h,'weight book')
        v.append(json.loads(b))
    w={}
    for k in ('hcsn','ewma'):
        best=v[1]['runs'][k][-1]
        need(best['selected']==[0,6],'pair')
        for tag in ARMS[:3]:
            z=best['witness']if tag=='pair'else v[0]['tests'][k]['trials'][tag]
            a=np.array(z['field'],dtype='<f4')
            need(z['certificate']['accepted']and np.array_equal(a[1],-a[0]) and
                 sha(a.tobytes())==z['weight_sha256'],'weights')
            w[k,tag]=a[1].astype(float)-a[0].astype(float)
    return w

def observers(x):
    p=np.repeat([.6,.75,.9],4)
    h=np.tile([0.,.02,.1,.3],3)
    pos=np.ones((len(x),len(p)))
    neg=pos.copy()
    for i in range(x.shape[1]):
        v=np.where(x[:,i,None]>0,p,1-p)
        pos,neg=v*((1-h)*pos+h*neg),(1-v)*((1-h)*neg+h*pos)
    need(np.isfinite(pos+neg).all() and min(pos.min(),neg.min())>1e-250,'domain')
    s=pos+neg
    d=pos-neg
    mass=d/s.sum(1,keepdims=True)
    b=mass.sum(1)
    pair=d[:,[0,6]]/s[:,[0,6]].sum(1,keepdims=True)
    return dict(pair=pair,parts=np.c_[b,d/s],mass=np.c_[b,mass]),b,pair.sum(1)

def run(out,parent,full,sub):
    weights=read(full,sub)
    root=open_fields(parent)
    state,decays=initial()
    rng=np.random.default_rng(SEED)
    records={}
    raw=hashlib.sha256()
    stat.LIMIT=20*TESTS
    for law in families:
        acc={}
        ties={}
        for j in range(N//CHUNK):
            x,y=draw(rng,CHUNK,law)
            raw.update(x.tobytes());raw.update(y.tobytes())
            z,t=trace(x,state,decays)
            extra,b,u=observers(np.vstack([x,-x]))
            truth=np.r_[y,-y]
            for key,f in [('hcsn',z),('ewma',t)]:
                H=m.features(np.vstack([f,-f]))
                old=m.score(root['prior_'+key],H)
                scores=dict(prior=old,blind12=b,blind2=u,high=np.where(abs(u)>.9,u,old))
                for arm in ARMS[:3]:
                    w=weights[key,arm]
                    base=H@w[:24]
                    added=extra[arm]@w[24:]
                    scores[arm]=base+added
                    scores[arm+'_without_state']=added
                    scores[arm+'_without_belief']=base
                for tag,value in scores.items():
                    need(np.isfinite(value).all(),'finite')
                    k=key+'_'+tag
                    ties[k]=ties.get(k,0)+int((value==0).sum())
                    r=((value>0)==(truth>0)).reshape(2,CHUNK).T.copy()
                    acc.setdefault(k,[]).append(r)
        a={k:np.concatenate(z)for k,z in acc.items()}
        tests={};diag={}
        for key in ('hcsn','ewma'):
            for arm in ARMS:
                k=key+'_'+arm
                cand=a[k]
                tests[k]=guarded(cand,a[key+'_prior'],.05 if law.kind=='static'else -.02)
                if arm in ARMS[:3]:
                    diag[k]={}
                    for control in (k+'_without_state',k+'_without_belief',key+'_blind2',key+'_blind12'):
                        diag[k][control]=[int((cand&~a[control]).sum()),int((a[control]&~cand).sum())]
        records[law.name]=dict(tests=tests,diag=diag,correct={k:int(z.sum())for k,z in a.items()},
            hashes={k:sha(np.packbits(z).tobytes())for k,z in a.items()},ties=ties)
        print('done',law.name,flush=True)
    save(out,'belief_panel.json',dict(n=N,chunk=CHUNK,seed=SEED,limit=stat.LIMIT,sample=raw.hexdigest(),
        books=FIXED,source=sha(Path(__file__).read_bytes()),results=records,
        passes={k:all(q['tests'][k]['all_pass']for q in records.values())for k in tests}))
