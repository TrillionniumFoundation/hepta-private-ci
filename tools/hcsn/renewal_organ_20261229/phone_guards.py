"""Frozen complete and spectral endpoints, two protected adapters and sequential one-bit replay."""
import sys,json,time
from pathlib import Path
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from phone_cone import Bins,valid,check
import phone_fixed as f
import phone_evaluate as ev
from sem_frozen import grade,paired,file_sha

R=128
ZERO=(0,)*10
FULL=(R,)*10
LIB='084108d2b0af95f7e65c9e27a8372b926947c37141cb330d264f6a3ff7259b3e'
SPLITS=('train','validation','test','A','B')
def endpoints():
    p=f.quantize(f.weights())
    s=p.copy()
    s[:,100:]=0
    return p,s

def merge(p,s,r):
    a=np.asarray(r,dtype='<i8')[:,None]
    check(a.shape==(10,1) and a.min()>=0 and a.max()<=R,'row movement')
    w=np.ascontiguousarray((R-a)*p+a*s)
    check(abs(w).max()<=2**31,'Q31')
    return w

def runtime(path):
    lib=f.native(path,LIB)
    class Proxy:pass
    # Reuse the checked shape wrapper and call the Q31 export.
    out=Proxy()
    out.acoustic_q24=lib.acoustic_q31
    a=np.full(121,f.Q,dtype='<i8')
    w=np.full((10,121),-(1<<31),dtype='<i8')
    v=f.readout(out,a,w)
    check((v[:10]==-121*2**55).all() and v[-1]==0,'extreme tie')
    w[3,0]+=1
    check(f.readout(out,a,w)[-1]==3,'near tie')
    return out

def dispatch(lib,X,r):
    p,s=endpoints()
    m=merge(p,s,r)
    a=np.array(r,dtype=np.int64)
    y=(R-a)*(X@p.T)+a*(X@s.T)
    z=np.stack([f.readout(lib,x,m) for x in X])
    check(np.array_equal(z[:,:10],y) and np.array_equal(z[:,-1],y.argmax(1)),'native')
    return z[:,-1]

def cap(rows):
    lo,hi=0,R
    for p,s,j in rows:
        for i in range(10):
            if i==j:continue
            d=R*(int(p[j])-int(p[i]))-int(i<j)
            a=int(s[j])-int(p[j])-int(s[i])+int(p[i])
            if a>0:lo=max(lo,-(d//a))
            elif a<0:hi=min(hi,d//(-a))
            elif d<0:return None
    return hi if hi>=lo else None

def project(old,archive,obs,feedback):
    # No truth here. Keep the original predicted class only for a positive feedback bit.
    start=time.monotonic()
    p,s=endpoints()
    a=obs@p.T
    b=obs@s.T
    y=((R-np.array(old))*a+np.array(old)*b).argmax(1)
    take=np.full(len(y),True) if feedback is None else feedback(y.copy())
    check(take.dtype==np.bool_ and take.shape==y.shape,'feedback')
    archive.extend((u.tolist(),v.tolist(),int(j)) for u,v,j in zip(a[take],b[take],y[take]))
    check(valid(archive,old,R),'old feasibility')
    system=Bins(10,R)
    system.build(archive)
    steps=system.best()
    check(steps is not None and valid(archive,steps,R),'top class')
    uniform=cap(archive)
    if uniform is not None:check(valid(archive,[uniform]*10,R),'global')
    return steps,dict(old=old,new=steps,prior_bits=0 if feedback is None else len(y),
        added=int(take.sum()),protected=len(archive),equal=True,uniform_max=uniform,
        total_inequalities=system.constraints,nontrivial=system.binding,components=system.components,
        implications=system.edges,feasibility_calls=system.calls,edit_seconds=time.monotonic()-start)

def snapshot(out,key,r):
    w=merge(*endpoints(),r)
    p=out/(key+'.json')
    with p.open('x') as a:json.dump(dict(steps=r,rows=w.tolist()),a,separators=(',',':'))
    saved=json.loads(p.read_bytes())
    check(saved['steps']==list(r) and np.array_equal(w,saved['rows']),'readback')
    return file_sha(p)

def data(base):
    corpus,parts,meta=ev.ds.partition(base)
    sets={}
    for k in SPLITS:
        names=parts[k]
        raw=ev.features(ev.ds.signals(corpus,names))
        sets[k]=(f.quantize(np.column_stack((raw/4.,np.ones(len(raw))))),ev.ds.truth(corpus,names)[0])
    return sets

def score(y,pred):
    return {k:dict(correct=int((v==y).sum()),macro=grade(v,y)['macro'],
             vs_parent=paired(v,pred['parent'],y),vs_spectrum=paired(v,pred['spectrum'],y),
             flips=int((v!=pred['parent']).sum())) for k,v in pred.items()}

def run(base,library,out):
    t0=time.monotonic()
    out.mkdir(mode=0o700)
    lib=runtime(library)
    sets=data(base)
    x=np.concatenate([sets[k][0] for k in SPLITS[:3]])
    truth=np.concatenate([sets[k][1] for k in SPLITS[:3]])
    configs={'parent':ZERO,'spectrum':FULL}
    receipts={}
    costs={}
    for name,feedback in [('blind',None),('positive',lambda v:v==truth)]:
        r,receipt=project(ZERO,[],x,feedback)
        configs[name]=r
        configs[name+'_uniform']=(receipt['uniform_max'],)*10
        receipts[name]=receipt
    prior=ZERO
    old=[]
    for i,k in enumerate(SPLITS[:4]):
        obs,y=sets[k]
        r,receipt=project(prior,old,obs,lambda v:v==y)
        key='round'+str(i+1)
        configs[key]=r
        receipts[key]=receipt
        prior=r
    records={k:snapshot(out,k,r) for k,r in configs.items()}
    results={}
    native_calls=0
    for k in ('old','A','B'):
        X,y=(x,truth) if k=='old' else sets[k]
        pred={}
        for name,r in configs.items():
            if name=='round4' and k=='A':continue
            begin=time.monotonic()
            pred[name]=dispatch(lib,X,r)
            costs[name]=costs.get(name,0)+time.monotonic()-begin
            native_calls+=len(X)
        results[k]=score(y,pred)
        if k=='old':
            check(results[k]['blind']['flips']==0 and not results[k]['positive']['vs_parent']['losses'],'protection')
        back=dispatch(lib,X,tuple(json.loads((out/'parent.json').read_bytes())['steps']))
        check(np.array_equal(pred['parent'],back),'revert')
        native_calls+=len(X)
    return dict(configs=configs,versions=records,updates=receipts,tests=results,
       gradient_steps=0,correctness_bits_used=True,native_calls=native_calls,rollback=True,
       seconds=time.monotonic()-t0,native_and_reference_seconds=costs,synthetic_bounds=True,
       passes=all(results['B']['round4'][m]>max(results['B'][k][m] for k in ('parent','spectrum'))
           for m in ('correct','macro')))
if __name__=='__main__':
    print(json.dumps(run(*(Path(a).resolve() for a in sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
