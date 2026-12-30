"""One frozen edit, paired comparisons, independent postal-digit transfer challenge."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from hashlib import sha256
import sys,json,zlib,base64
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
import drift_world as w
import drift_guard as g
import decoder_factor as exact
from decoder_hcsn import sigmoid

ARMS=('noop','exact','shrink','contrast','template','plain','metric')


def protocol():
    src=('decoder_hcsn.py','decoder_guard.py','decoder_factor.py','decoder_protocol.json',
         'drift_world.py','drift_guard.py','drift_score.py')
    return dict(source={x:sha256((ROOT/x).read_bytes()).hexdigest() for x in src},
                input_digests={'digits.csv.gz':w.h.DIGITS_SHA,'zip.test.RData':w.USPS},
                data='UCI index modulo 7 old 0,1 edit 2,3,4 internal 5,6. External USPS 2007 all rows',
                primary='metric vs parent on external USPS: MSE, affine-invariant error, cyclic mismatch',
                arms=ARMS,parents='new hand-set FP64 HCSN with Q18 hidden and Q20 last weights',
                limits=dict(row_l1='1/2',max='1/16',rms='1/64',mse_increase='1/512'),
                conditional_control='roll the same held-out logit increments by one image',
                low_precision='round to Q4 before a fresh validation, no silent acceptance',
                note='UCI had been used in preceding diagnostics. USPS not used for editing.')


def digest(x):return sha256(x.astype('<i8').tobytes()).hexdigest()


def affine_oracle(pred,y):
    # Remove all freedom to improve merely by changing per-example brightness or contrast.
    a=pred-pred.mean(1,keepdims=True)
    b=y-y.mean(1,keepdims=True)
    cov=np.sum(a*b,axis=1)
    return (np.sum(b*b,axis=1)-cov**2/np.maximum(1e-30,np.sum(a*a,axis=1)))/y.shape[1]


def assess(X,T,W,D):
    z=w.logits(X,W)
    d=w.logits(X,D)
    p=sigmoid(z)
    q=sigmoid(z+d)
    old=np.mean((p-T)**2,axis=1)
    new=np.mean((q-T)**2,axis=1)
    change=new-old
    err=(p-q)**2
    oa,na=affine_oracle(p,T),affine_oracle(q,T)
    cyclic=sigmoid(z+np.roll(d,1,axis=0))
    altered=np.mean((cyclic-T)**2,axis=1)
    stats=dict(n=len(X),parent=float(old.mean()),child=float(new.mean()),gain=float(-change.mean()),
               improved=int((new<old).sum()),worse=int((new>old).sum()),worst_increase=float(change.max()),
               peak=float(np.sqrt(np.max(err))),max_rms=float(np.sqrt(np.max(np.mean(err,axis=1)))),
               affine_parent=float(oa.mean()),affine_child=float(na.mean()),
               affine_improved=int((na<oa).sum()),affine_worse=int((na>oa).sum()),
               cyclic=float(altered.mean()),beats_cyclic=int((new<altered).sum()),
               mean_abs_brightness_change=float(np.mean(np.abs(q.mean(1)-p.mean(1)))),
               amplitude_before=float(np.mean(p.std(1))),amplitude_after=float(np.mean(q.std(1))))
    return stats,change


def report(P,Tp,E,Te,W,arm):
    info={}
    if arm in ('noop','exact'):
        D=np.zeros_like(W)
        if arm=='exact':
            try:exact.direction(P[:,:64]/w.Q,E[0,:64]/w.Q)
            except ValueError as ex:info['refusal']=str(ex)
            else:raise AssertionError('rank')
            w.need('spans all' in info['refusal'],'full rank')
        cert=dict(status='unchanged')
        raw=D
    else:
        raw,info=g.propose(P,Tp,E,Te,W,arm)
        child,cert=g.transaction(P,Tp,E,Te,W,raw)
        D=child-W
        candidate,_=assess(P,Tp,W,raw)
        info['attempted_old']=candidate
    old,delta=assess(P,Tp,W,D)
    edit,ed=assess(E,Te,W,D)
    if cert['status']=='commit':
        ub=np.array(cert['old_mse_num'])/cert['den_mse']
        un=np.array(cert['edit_mse_num'])/cert['den_mse']
        w.need(np.all(delta<=ub+1e-14) and np.all(ed<=un+1e-14),'risk envelope')
        info.update(certified_old_worst=float(ub.max()),certified_edit_gain=float(-un.mean()),
          certified_improved_edit_rows=int((un<0).sum()),
          old_peak_upper=max(cert['old_max_num'])/cert['den_max'],
          old_rms_upper=float(np.sqrt(max(cert['old_msd_num'])/cert['den_mse'])))
    info['max_l1']=float(np.sum(np.abs(D),axis=0).max()/w.R)
    return D,dict(old=old,edit=edit,info=info,receipt=cert,hash=digest(W+D))


def faults(P,Tp,E,Te,W,D):
    pin=digest(W)
    cases=dict(reversed=-D,over_budget=4*D,
               q4=np.rint(D/(w.R//16)).astype(np.int64)*(w.R//16),
               noop=0*D)
    jump=0*D
    jump[-1]=w.R//8
    cases['old_drift']=jump
    small=0*D
    small[-1]=w.R//32
    cases['old_mse']=small
    out={}
    for k,altered in cases.items():
        child,cert=g.transaction(P,Tp,E,Te,W,altered)
        same=np.array_equal(W,child)
        w.need(digest(W)==pin and same==(cert['status']=='reject'),'rollback')
        out[k]=dict(status=cert['status'],reason=cert.get('reason'),restored=same,
                    nonzero=int(np.count_nonzero(altered)))
    return out


def main():
    protocol_raw=(ROOT/'drift_protocol.json').read_bytes()
    w.need(json.loads(protocol_raw)==json.loads(json.dumps(protocol())),'protocol')
    Tp,Te,Ti=w.parts()
    P,E=w.keys(Tp),w.keys(Te)
    W=w.parent(Tp)
    outcomes,models={},{}
    for name in ARMS:
        models[name],outcomes[name]=report(P,Tp,E,Te,W,name)
    errors=faults(P,Tp,E,Te,W,models['metric'])
    D=models['metric']
    # All weights, including comparison arms, frozen before either evaluation.
    for group,T in [('internal',Ti),('postal',w.view(w.postal()))]:
        X=w.keys(T)
        for name in ARMS:
            outcomes[name][group]=assess(X,T,W,models[name])[0]
    return dict(protocol=sha256(protocol_raw).hexdigest(),numpy=np.__version__,python=sys.version.split()[0],
                parent=digest(W),protected=digest(P),new=digest(E),arms=outcomes,faults=errors,
                delta_le_i32_zlib_base64=base64.b64encode(zlib.compress(D.astype('<i4').tobytes(),9)).decode(),
                service_actions=0,model_checkpoint=False)


if __name__=='__main__':
    print(json.dumps(protocol() if '--freeze' in sys.argv else main(),sort_keys=True,indent=1))
