"""Read only two existing training members. Match frozen old constraints before adding b."""
from pathlib import Path
import gzip,hashlib,json,io,zipfile
import numpy as np
def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok):
    if not ok:raise ValueError('frozen train contract')
def read(folder):
    archive=(folder/'r2.zip').read_bytes()
    old=(folder/'old.json').read_bytes()
    check(sha(archive)=='7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9')
    check(sha(old)=='9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        train=z.read('results/TRAIN_EPISODES.jsonl.gz')
        weights=z.read('results/FIELDS.npz')
    check(sha(train)=='4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea')
    rows=[json.loads(line) for line in gzip.decompress(train).splitlines()]
    check(len(rows)==384 and all(r['split']=='train' for r in rows))
    names=('hcsn','ewma')
    with np.load(io.BytesIO(weights),allow_pickle=False) as f:
        inputs={name:f[name+'_prior'] for name in names}
    return rows,inputs,json.loads(old)['probes']

def problem(rows,previous,plan,name):
    h=np.array([r['features'][name] for r in rows],'<f8')
    b=np.array([r['scores']['unknown_bayes'] for r in rows],'<f8')
    labels=np.array([r['label'] for r in rows])
    static=np.array([r['kind']=='static' for r in rows])
    check(h.shape==(384,24) and b.shape==(384,) and static.sum()==128 and set(labels)=={-1,1})
    check(previous.shape==(2,24) and previous.dtype==np.dtype('<f4'))
    check(np.array_equal(previous[0],-previous[1]) and np.isfinite(previous).all())
    z=h@previous.astype(float).T
    scores=z[:,1]-z[:,0]
    old=np.where(scores>0,1,-1)
    chosen=[12010000,12010004,12010007,12010010]
    must=np.array([r['seed'] in chosen for r in rows])
    check(must.sum()==8 and np.all(static[must]) and np.all(old[must]!=labels[must]))
    protected=static&(old==labels)
    idx=np.flatnonzero(~static|protected|must)
    check(protected.sum()==90 and len(idx)==354)
    y=np.where(must[idx],labels[idx],old[idx])
    required=np.where(must[idx],.0001,np.maximum(.05*abs(scores[idx]),.0001))
    scales=np.sqrt(np.maximum(np.mean(h*h,axis=0),1e-12))
    check(plan['selected_seeds']==chosen and plan['constraint_row_indices']==idx.tolist())
    check(plan['constraint_row_ids']==[r['row_id'] for r in (rows[i] for i in idx)])
    check(plan['constraint_signs']==y.tolist() and np.array_equal(plan['rms'],scales))
    # Exact stored margins have priority over summation-order noise.
    discrepancy=float(np.max(abs(required-np.array(plan['required_margins']))))
    check(discrepancy<1e-14)
    H=np.column_stack((h,b))
    check(np.isfinite(H).all() and abs(H).max()<1+2e-12)
    return dict(H=H,prior=np.pad(previous,((0,0),(0,1))),labels=labels,static=static,
                old=old,indices=idx,y=y,mu=np.array(plan['required_margins']),
                diff=discrepancy,rms=np.r_[scales,np.sqrt(max(np.mean(b*b),1e-12))])
