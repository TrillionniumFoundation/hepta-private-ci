"""Read-only checks for the pinned V2 editor. No selection and no new waveforms."""
from pathlib import Path
import json
import sys
import numpy as np
import transfer as t


def verify(fit_dir,folder):
    lock,w=t.load(folder)
    d,y,_=t.train_data(fit_dir)
    a,b,alpha,project,ridge=lock['selected']
    t.check(project and ridge==0 and (a,b,alpha)==(.5,1.,.5))
    # Build the projector from the Gram pseudoinverse to avoid using the SVD factors in fit().
    h=t.encode(d,a,b)
    center=h.mean(0)
    scale=np.sqrt(np.maximum(np.var(h,axis=0)**.5,1e-6))
    x=(h-center)/scale
    groups=np.repeat(np.eye(4),20,axis=1)@x/20
    gram=groups@groups.T
    p=np.eye(x.shape[1])-groups.T@np.linalg.pinv(gram,hermitian=True,rcond=1e-11)@groups
    z=x@p
    normalized=z/np.linalg.norm(z,axis=1,keepdims=True)
    coeff=np.stack([normalized[y==k].sum(0)-.1*normalized.sum(0) for k in range(10)])
    coeff=(coeff/np.linalg.norm(coeff,axis=1,keepdims=True))@p
    t.check(np.max(abs(coeff-w[2:]))<=1e-7)
    t.check(np.array_equal(w[:2],np.vstack([center,scale]).astype('<f4')))
    k,g=lock['rule']
    bound=lock['row_norm_bound']
    series=t.v1.score(h,w)
    observed,bias=t.stream(series,(k,g),bound)
    expected=np.stack([v-g*series[:i].sum(0)/(k+i) for i,v in enumerate(series)])
    delta=np.max(abs(expected-observed))
    t.check(delta<1e-12)
    for i in range(len(series)):
        modified=series.copy()
        modified[i:]*=-1
        check,_=t.stream(modified,(k,g),bound)
        t.check(np.all(check[:i]==observed[:i]))
        t.check(np.max(abs((check[i]-modified[i])-(observed[i]-series[i])))<=1e-12)
    return dict(schema='hepta.audio.v2.training-audit',editor_source=t.sha(Path(__file__).read_bytes()),
                lock=t.sha((folder/'LOCK.json').read_bytes()),data='fit only',
                max_float32_weight_delta=float(np.max(abs(coeff-w[2:]))),
                projector_idempotence_error=float(np.max(abs(p@p-p))),
                speaker_dot_after_storage=float(np.max(abs(groups@w[2:].T))),
                speaker_dot_unprojected=float(np.max(abs(groups@t.controls(d,y,lock['selected'])[0]['no_projection'][2:].T))),
                inclusive_future_mutations_passed=len(series),causal_max_abs=float(delta),
                train_seen_speakers=4,held_utterances_read=0)


if __name__=='__main__':
    print(json.dumps(verify(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
