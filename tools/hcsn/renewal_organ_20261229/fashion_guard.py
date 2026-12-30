"""Same finite Q31 editor and HIA ABI as speech. Only the two hand endpoints change."""
import json,os,sys,time,zipfile,struct
from pathlib import Path
from hashlib import sha256
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import phone_guards as g
import phone_negative as neg
import phone_cone as cone
import sem_heads as heads
import sem_frozen as frozen
import phase_packets as im
import stem_population as pool
from phase_core import check

SPLITS=('train','validation','test')
ARMS=('parent','pose','blind','positive','gen1','gen2','gen3','gen4')
COMMIT='b2617bb6d3ffa2e429640350f613e3291e10b141'
def h(b):return sha256(b).hexdigest()
def sources():
    return {p.name:frozen.file_sha(p) for p in [Path(__file__),*[Path(m.__file__) for m in
        [g,g.f,neg,cone,heads,frozen,im,im.p,pool,pool.d]]]}
def public(base):
    a=base/'fashion_subset.zip'
    check(frozen.file_sha(a)==frozen.SUBSETS['image'],'source')
    with zipfile.ZipFile(a) as z:
        m=json.loads(z.read('manifest.json'))
        check(m['publisher_commit']==COMMIT,'version')
        previous={z0.tobytes() for k in SPLITS for z0 in
                  np.frombuffer(z.read(k+'.images.u8'),dtype='u1').reshape(-1,784)}
    return m,previous
def source(base,m,train=False,labels=False):
    n=60000 if train else 10000
    k=('train' if train else 't10k')+('-labels-idx1-ubyte' if labels else '-images-idx3-ubyte')
    hdr=struct.pack('>II',2049,n) if labels else struct.pack('>IIII',2051,n,28,28)
    raw=(base/'fg_full'/k).read_bytes()
    check(h(raw)==m['source_files'][k]['sha256'] and raw.startswith(hdr),'idx '+k)
    return np.frombuffer(raw,dtype='u1',offset=len(hdr)).reshape((n,) if labels else (n,784))
def reserve(base):
    m,previous=public(base)
    x=source(base,m)
    keep=[];seen=set();old=dups=0
    for i,u in enumerate(x):
        b=u.tobytes()
        if b in previous:old+=1
        elif b in seen:dups+=1
        else:keep.append(i)
        seen.add(b)
    ids=np.asarray(keep,dtype='<i8')
    check(len(ids)+old+dups==10000 and len(ids)>0,'coverage')
    return x[ids].astype(float)/255.,ids,dict(exposed=old,duplicate=dups,
        previous_pixel_count=len(previous),kept=len(ids),id_digest=h(ids.tobytes()))
def end_rows():
    a=np.zeros((10,121));b=np.zeros_like(a)
    a[:,:64]=heads.silhouettes()@im.A.T
    b[:,64:74]=np.eye(10)
    return g.f.quantize(a),g.f.quantize(b)
def features(x):
    rows,bias=pool.bank('image')
    result=[]
    flips=np.zeros(2,dtype=int)
    left,right=end_rows()
    for start in range(0,len(x),256):
        raw=x[start:start+256]
        # Exact integer recurrence of phase_core.Fixed. Uses CPU vector arithmetic for the front end.
        Y=np.full((len(raw),64),int(im.O*im.Q),dtype='<i8')
        for t in range(28):
            v=raw[:,28*t:28*(t+1)]@im.W[t].T
            check(np.max(abs(v))<=1+2e-14,'normalized drive')
            drive=np.rint((im.O+im.G*v)*im.Q).astype('<i8')
            Y=(63*Y+drive)//64
        rec=im.legacy(im.words(Y))
        z=np.zeros((len(Y),120))
        z[:,:64]=heads.contrast(rec)@im.A.T
        u,_=pool.direct(z,rows,bias)
        s=pool.A/np.sqrt(pool.A**2+(z*z).sum(1))
        check(u.min()>0 and u.max()<1,'open interval')
        proj=((np.log(u)-np.log1p(-u))/s[:,None]+35)/32
        check(abs(proj).max()<=1+1e-11,'bounded')
        X=np.zeros((len(z),121))
        X[:,:64]=z[:,:64];X[:,64:74]=np.clip(proj,-1,1)
        X=g.f.quantize(X)
        for j,(ref,w) in enumerate([(heads.image_scores(rec),left),(u,right)]):
            flips[j]+=int(np.sum(ref.argmax(1)!=(X@w.T).argmax(1)))
        result.append(X)
    return np.concatenate(result),flips.tolist()
def dispatch(lib,X,w):
    a=np.stack([g.f.readout(lib,x,w) for x in X])
    check(np.array_equal(a[:,:10],X@w.T) and np.array_equal(a[:,-1],a[:,:10].argmax(1)),'HIA')
    return a[:,-1]
def adapt(X,y,lib):
    left,right=end_rows()
    def vote(r,x):return dispatch(lib,x,g.merge(left,right,r))
    base=vote(g.ZERO,X)
    a,b=X@left.T,X@right.T
    versions={'parent':g.ZERO,'pose':g.FULL}
    for k,keep in [('blind',np.ones(len(X),dtype=bool)),('positive',y==base)]:
        rows=[(p.tolist(),q.tolist(),int(t)) for p,q,t in zip(a[keep],b[keep],base[keep])]
        versions[k]=neg.solve(rows)
        check(np.array_equal(vote(versions[k],X[keep]),base[keep]),'retention')
    old=[]
    steps=g.ZERO
    log=[]
    pins=[]
    for i,idx in enumerate(np.split(np.arange(len(X)),4),1):
        v=vote(steps,X[idx])
        scores=(128-np.array(steps))*a[idx]+np.array(steps)*b[idx]
        check(np.array_equal(v,scores.argmax(1)),'current')
        # The solver sees one bit per parent response, with no truth class for mistakes.
        fb=v==y[idx]
        pos,negatives=neg.candidates(scores,a[idx],b[idx],fb)
        old.extend(pos)
        pins.extend(idx[fb])
        check(cone.valid(old,steps,128),'parent obligations')
        accepted=[];rejected=[]
        for j,k,t,row in negatives:
            check(not cone.valid([row],steps,128),'violated')
            if neg.solve(old+[row]) is not None:
                old.append(row);accepted.append([j,k])
            else:rejected.append([j,k])
        child=neg.solve(old)
        check(child is not None and cone.valid(old,child,128),'child obligations')
        ok=vote(child,X[pins])
        check(np.array_equal(ok,y[pins]),'old answer drift')
        check(np.array_equal(vote(steps,X[idx]),v),'rollback')
        versions['gen'+str(i)]=child
        log.append(dict(bits=len(idx),new_positives=len(pos),positive_total=len(pins),
            accepted=accepted,rejected=rejected,rollback=True,protected_losses=0,
            changes=int(np.sum(vote(child,X[idx])!=v))))
        steps=child
    return versions,log
def capture(base,library,out):
    t=time.monotonic()
    out.mkdir(mode=0o700)
    lib=g.runtime(library)
    train,m=features(frozen.field(base,'image','train','x'))
    y=frozen.field(base,'image','train','label')
    versions,log=adapt(train,y,lib)
    check(tuple(versions)==ARMS,'versions')
    left,right=end_rows()
    weights={k:g.merge(left,right,steps) for k,steps in versions.items()}
    w=frozen.lock_weights(out/'assigned.npz',weights)
    x,ids,partition=reserve(base)
    vals,f=features(x)
    answers={k:dispatch(lib,vals,w[k]) for k in ARMS}
    frozen.lock_weights(out/'votes.npz',answers)
    record=dict(sources=sources(),library=g.LIB,versions=versions,summary=log,partition=partition,
        train_flips=m,reserve_flips=f,scores_checked=10*len(answers)*len(vals),
        votes=frozen.file_sha(out/'votes.npz'),weights=frozen.file_sha(out/'assigned.npz'),
        source_commit=COMMIT,seconds=time.monotonic()-t)
    with (out/'seal.json').open('x') as a:json.dump(record,a,sort_keys=True)
    return dict(pin=frozen.file_sha(out/'seal.json'),capture=record)
def metrics(pred,y):
    scores={k:frozen.grade(v,y) for k,v in pred.items()}
    def wins(a,b):
        s=pred[a]==y
        t=pred[b]==y
        return dict(gains=int((s&~t).sum()),losses=int((~s&t).sum()),changed=int((pred[a]!=pred[b]).sum()),
            dominates=all(scores[a][k]>scores[b][k] for k in ('correct','macro')))
    pairs={a:{b:wins(a,b) for b in ('parent','pose','gen1')} for a in ARMS}
    return dict(scores=scores,pairs=pairs,counts=np.bincount(y,minlength=10).tolist(),
        improves=pairs['gen4']['gen1']['dominates'],
        passes=all(v['dominates'] for v in pairs['gen4'].values()))
def evaluate(base,out,pin):
    check(frozen.file_sha(out/'seal.json')==pin,'pin')
    r=json.loads((out/'seal.json').read_bytes())
    check(r['sources']==sources() and r['votes']==frozen.file_sha(out/'votes.npz') and
          r['weights']==frozen.file_sha(out/'assigned.npz'),'code, votes and weights')
    _,ids,part=reserve(base)
    check(part==r['partition'],'held pixels')
    with np.load(out/'votes.npz',allow_pickle=False) as z:
        pred={k:z[k] for k in ARMS}
    check(all(v.shape==ids.shape and v.min()>=0 and v.max()<10 for v in pred.values()),'outputs')
    m,_=public(base)
    y=source(base,m,labels=True)[ids].astype(np.int64)
    exposed={b.tobytes() for b in source(base,m,train=True)}
    mask=np.array([b.tobytes() not in exposed for b in source(base,m)[ids]])
    results=metrics(pred,y)
    other=metrics({k:v[mask] for k,v in pred.items()},y[mask])
    return dict(primary=results,pin=pin,train_duplicates=int((~mask).sum()),further_filtered=other,
        passes=results['passes'] and other['passes'])
if __name__=='__main__':
    if sys.argv[1]=='capture':q=capture(*(Path(p).resolve() for p in sys.argv[2:]))
    elif sys.argv[1]=='grade':q=evaluate(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    else:raise ValueError('mode')
    print(json.dumps(q,sort_keys=True,indent=2,allow_nan=False))
