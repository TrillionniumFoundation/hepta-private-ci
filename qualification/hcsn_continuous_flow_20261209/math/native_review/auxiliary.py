"""Independent selected-moment scores and full least-squares replay on the 5995 fit rows."""
import sys,os,json
from pathlib import Path
from hashlib import sha256
if __name__=='__main__': os.sched_setaffinity(0,{2})
for key in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[key]='1'
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'scan_review'))
import review as ref
PINS={'training/inputs.bin':'d4866dc8681193e065c25e065059455cf07fa7c78d6165668d9b2602acb23bc8',
      'training/labels.u8':'05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7',
      'public_test/inputs.bin':'6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81',
      'public_test/labels.u8':'d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1'}
def sha(p):return sha256(p.read_bytes()).hexdigest()
def raw(root):
    a={}
    for path,pin in PINS.items():
        q=root/'inputs'/path
        assert sha(q)==pin
        a[path]=np.fromfile(q,'u1')
    X=np.concatenate([a[k+'/inputs.bin'][12:].reshape(-1,8,2) for k in ['training','public_test']])/50.-1.
    Y=np.concatenate([a[k+'/labels.u8'] for k in ['training','public_test']])
    S=np.r_[np.arange(7494)%5==0,np.full(3498,2)]
    assert list(np.bincount(S))==[5995,1499,3498] and len(Y)==len(X)==len(S)
    return X,Y,S

def features(X,P,table,pick):
    H=np.empty((len(X),len(pick)))
    recent=np.arange(16385)/4096
    # Breadth-first split into segments of 8,4,2,1 frames.
    blocks=[slice(offset,offset+w) for w in (8,4,2,1) for offset in range(0,8,w)]
    for j,idx in enumerate(pick.tolist()):
        block,center=divmod(idx,140)
        sl=blocks[block]
        v=X[:,sl]-P[center,sl]
        d=np.cumsum(np.einsum('btj,btj->bt',v,v),axis=1)/(2*np.arange(1,1+v.shape[1]))
        f=np.interp(d,recent,table[:,1]); z=np.interp(d,recent,table[:,0])
        # Track enabled probability and the two disjoint first moments.
        ready=np.ones(len(X)); mr=mb=0.
        for rate,mark in zip(f.T,z.T):
            event=ready*rate
            mr,mb=(1-rate)*mr+mb,event*mark
            ready=1.-event
        H[:,j]=mr+mb
    return H

def auxiliary(root):
    X,Y,S=raw(root)
    truth=json.loads((ROOT/'pulse_scan'/'COMPACT_RESULT.json').read_bytes())
    a=root/'pulse_scan'/'run001'/'bank.npz'
    b=root/'pulse_scan'/'compact'/'COMPACT.npz'
    assert sha(a)==truth['bank'] and sha(b)==truth['weights']
    bank=np.load(a,allow_pickle=False)
    fit=np.load(b,allow_pickle=False)
    report=dict(pins=PINS,bank=sha(a),weights=sha(b),seeds={})
    scores={}
    for seed in [123,456,789]:
        key=str(seed)+'_Exact_greedy'
        P,ties=ref.ordered_centers(X[S==0],Y[S==0],seed)
        assert np.array_equal(P,bank[str(seed)+'_proto'].reshape(-1,8,2))
        sel,W,c,pred=[fit[key+'_'+n] for n in ['pick','W','b','pred']]
        assert len(np.unique(sel))==140 and max(sel)<2100
        H=features(X,P,bank['table'],sel)
        w,bias,out,condition=ref.replay_fit(H,Y,S)
        archived=H@W+c
        err=dict(W=ref.absmax(w-W),b=ref.absmax(bias-c),logit4=4*ref.absmax(archived-out))
        assert max(err.values())<1e-8
        assert np.array_equal(archived.argmax(1),pred) and np.array_equal(out.argmax(1),pred)
        metrics=ref.metrics(out,Y,S)
        for k,v in metrics.items():
            assert v['correct']==truth['scores'][key][k]['correct']
            assert abs(v['macro_f1']-truth['scores'][key][k]['macro_f1'])<1e-12
        scores[seed]=(4*archived[S>0]).copy()
        assert np.all(np.diff(np.sort(scores[seed],axis=1),axis=1)>0)
        report['seeds'][str(seed)]=dict(errors=err,condition=condition,center_ties=len(ties),
               metrics=metrics,auxiliary_predictions_sha256=sha256(pred[S>0].tobytes()).hexdigest(),
               smallest_pairwise_gap=float(np.diff(np.sort(scores[seed],axis=1),axis=1).min()))
        print(seed,metrics,err,flush=True)
    return Y[S>0],scores,report

if __name__=='__main__':
    _,_,d=auxiliary(Path(sys.argv[1]))
    (HERE/'AUXILIARY.json').write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')

