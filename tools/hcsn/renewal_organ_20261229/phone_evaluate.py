"""Dev and reserved views. Votes must be committed by digest before separate evaluation."""
from pathlib import Path
import time,json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import phone_data as ds
import phone_manual as design
from sem_frozen import file_sha,lock_weights,grade,paired
from sem_heads import audio_features
from phase_core import check
GROUPS={'development':['train','validation','test'],'A':['A'],'B':['B']}
ARMS=['old','prefix','full','restored','muted_spectrum','muted_cues','reverse']

def source():
    return {p.name:file_sha(p) for p in (Path(__file__),Path(design.__file__),Path(ds.__file__))}
def features(items):
    return np.stack([design.observation(x) for x in items])
def capture(base,out,key):
    t=time.monotonic()
    out.mkdir(mode=0o700)
    w,b=design.rows()
    check(w.shape==(10,120) and b.shape==(10,),'rows')
    params=lock_weights(out/'rows.npz',dict(w=w,b=b))
    corpus,splits,meta=ds.partition(base)
    votes={}
    for part in GROUPS[key]:
        x=ds.signals(corpus,splits[part])
        prefix=ds.packet(x)
        state,recon=ds.sparse(prefix)
        vals={'old':audio_features(state)[0]}
        def run(u):
            y=u@params['w'].T+params['b']
            check(np.isfinite(y).all(),'finite')
            return y
        fl=features(x)
        vals.update(prefix=run(features(prefix)),full=run(fl),restored=run(features(recon)))
        mu=fl.copy()
        mu[:,:100]=0
        vals['muted_spectrum']=run(mu)
        vals['muted_cues']=fl[:,:100]@params['w'][:,:100].T
        vals['reverse']=run(features([u[::-1].copy() for u in x]))
        check(set(vals)==set(ARMS),'arm set')
        for tag,s in vals.items():votes[part+'_'+tag]=s.argmax(1)
    lock_weights(out/'votes.npz',votes)
    info=dict(cpu=True,elapsed_seconds=time.monotonic()-t,group=key,source=source(),data=meta,
          parameters=w.size+b.size,files={k:file_sha(out/k) for k in ('votes.npz','rows.npz')})
    with (out/'pin.json').open('x') as f:json.dump(info,f,allow_nan=False,sort_keys=True,indent=1)
    return dict(capture=info,pin=file_sha(out/'pin.json'))

def evaluate(base,out,pin):
    check(file_sha(out/'pin.json')==pin,'pin')
    info=json.loads((out/'pin.json').read_bytes())
    check(source()==info['source'],'source')
    check(set(info['files'])=={'rows.npz','votes.npz'},'artifacts')
    for n,s in info['files'].items():check(file_sha(out/n)==s,n)
    with np.load(out/'votes.npz',allow_pickle=False) as f:v={k:f[k] for k in f.files}
    corpus,splits,m=ds.partition(base)
    check(m==info['data'],'partitions')
    stats={}
    for part in GROUPS[info['group']]:
        y,speaker=ds.truth(corpus,splits[part])
        x={k:v[part+'_'+k] for k in ARMS}
        check(all(a.shape==y.shape and a.min()>=0 and a.max()<10 for a in x.values()),'predictions')
        scores={k:grade(a,y) for k,a in x.items()}
        comparisons={a+'_vs_'+b:paired(x[a],x[b],y) for a,b in
           [('prefix','old'),('full','old'),('full','prefix'),('prefix','restored'),('full','reverse')]}
        per=[]
        for j in np.unique(speaker):
            take=speaker==j
            per.append(dict(n=int(take.sum()),correct={k:int((u[take]==y[take]).sum()) for k,u in x.items()}))
        per.sort(key=lambda item:(item['n'],tuple(item['correct'][k] for k in ARMS)))
        trial=all(scores[k][field]>scores['old'][field] for k in ('prefix','full') for field in ('correct','macro'))
        stats[part]=dict(class_n=np.bincount(y,minlength=10).tolist(),scores=scores,paired=comparisons,
            speakers=per,passes=trial,no_regression=not comparisons['full_vs_old']['losses'])
    return dict(result=stats,pin=pin,passes=all(a['passes'] for a in stats.values()))

if __name__=='__main__':
    mode,base,out,arg=sys.argv[1:]
    if mode=='capture':z=capture(Path(base),Path(out),arg)
    elif mode=='grade':z=evaluate(Path(base),Path(out),arg)
    else:raise ValueError(mode)
    print(json.dumps(z,sort_keys=True,indent=2,allow_nan=False))
