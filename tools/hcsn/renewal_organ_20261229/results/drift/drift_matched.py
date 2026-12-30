"""Post hoc descriptive comparison at the same old RMS allowance. No new test claim."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from hashlib import sha256
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
import drift_world as w
import drift_score as s
import drift_guard as g


def main():
    raw=(ROOT/'drift_score.json').read_bytes()
    prior=json.loads(raw)['arms']
    names=[k for k,v in prior.items() if v['receipt']['status']=='commit']
    cap=min(prior[k]['info']['old_rms_upper'] for k in names)
    Tp,Te,_=w.parts()
    P,E=w.keys(Tp),w.keys(Te)
    W=w.parent(Tp)
    models={}
    stats={}
    for k in names:
        D,_=g.propose(P,Tp,E,Te,W,k)
        w.need(s.digest(W+D)==prior[k]['hash'],'base')
        factor=.99*cap/prior[k]['info']['old_rms_upper']
        attempt=np.rint(D*factor).astype(np.int64)
        child,cert=g.transaction(P,Tp,E,Te,W,attempt)
        w.need(cert['status']=='commit','failed verification after rescaling')
        ub=float(np.sqrt(max(cert['old_msd_num'])/cert['den_mse']))
        w.need(ub<=cap,'unmatched')
        models[k]=child-W
        stats[k]=dict(factor=factor,old_rms_upper=ub,old_mse_upper=max(cert['old_mse_num'])/cert['den_mse'],
                      old=s.assess(P,Tp,W,child-W)[0],edit=s.assess(E,Te,W,child-W)[0])
    # Check a deliberately coarse merge separately, including actual harm at old rows.
    D,_=g.propose(P,Tp,E,Te,W,'metric')
    coarse=np.rint(D/(w.R//16)).astype(np.int64)*(w.R//16)
    child,cert=g.transaction(P,Tp,E,Te,W,coarse)
    comparison=dict(status=cert['status'],old=s.assess(P,Tp,W,child-W)[0],
                    edit=s.assess(E,Te,W,child-W)[0])
    T=w.view(w.postal())
    X=w.keys(T)
    comparison['postal']=s.assess(X,T,W,child-W)[0]
    for k in names:stats[k]['postal']=s.assess(X,T,W,models[k])[0]
    return dict(score=sha256(raw).hexdigest(),script=sha256(Path(__file__).read_bytes()).hexdigest(),
        posthoc=True,matched_old_rms_cap=cap,arms=stats,q4=comparison,service_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
