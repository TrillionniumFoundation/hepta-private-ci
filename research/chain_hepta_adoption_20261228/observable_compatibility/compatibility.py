"""Readout compatibility for a known local classifier, using complete synthetic log probabilities."""
import hashlib, importlib.util, json, sys, time
from pathlib import Path
import numpy as np

SEED = "ec29ebe0b4f0bb0bf7c5f7689ee561a01bac8209c7cf00c457ed247e49a04b5d"
PRED = "46066935ce0667495422aca588e0eaaa30f3580dd0152ec28b66436d442b40f2"
PROJECTION = [
"c7b2b5ee10ec0214de772a67273d55a1c23aa98d797b02f16c3c1a651ea5e8db",
"9b53c0b9d588eacf09b7d3a4faae4b2a2e194970df6730f7df2a307940e281c9",
"74dc831eb79370dca086610fe17c444937dde2be021dc359b3cb6ba1cdcf1317",
"06b53742c7677dcfac0a47a5a1a776ab028f1f00e0da02f1bca8d00a7d9a21fb"]

def need(test,why):
    if not test:raise ValueError(why)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def fixed(path,name,pin):
    need(digest(path.read_bytes())==pin,name)
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod

def center(scores):
    return scores-scores.mean(1,keepdims=True)

def logprobs(scores):
    shifted=scores-scores.max(1,keepdims=True)
    return shifted-np.log(np.exp(shifted).sum(1,keepdims=True))

def trial(inputs,source,truth,candidate,header):
    target=inputs@source.T
    score=inputs@candidate.T
    reference=target.argmax(1).astype('<i8')
    pred=score.argmax(1).astype('<i8')
    need(digest(reference.tobytes())==PRED,"retained baseline")
    delta=center(score)-center(target)
    margins=np.diff(np.partition(target,-2,axis=1)[:,-2:],axis=1).ravel()
    bound=np.max(delta,axis=1)-np.min(delta,axis=1)
    guaranteed=margins>bound
    need(np.all(pred[guaranteed]==reference[guaranteed]),"gap check")
    return dict(changed=int((pred!=reference).sum()),hits=int((pred==truth).sum()),
                unchanged_by_gap=int(guaranteed.sum()),pred=digest(pred.tobytes()),
                min_gap=float(margins.min()),max_shift_range=float(bound.max()),
                centered_max=float(np.max(abs(delta))),
                changed_coefficients=int((source!=candidate).sum()),
                packed=digest(header+candidate.T.astype('<f4').tobytes()))

def run(signal,model,feature,solver):
    m=fixed(feature,'f144','c0e67ea8604c64c87096b5cb6f0e2aebcacb4e02faec6f38d00b139842bd425f')
    api=fixed(solver,'parameter_field','9781cfd4c316bdbbf7148be2c65e3351c85c43008bcc58fe9f053ae7c2f18487')
    with np.load(signal,allow_pickle=False) as z:
        x,y,g,k=[z[key].astype('<f4' if key=='x' else '<i8') for key in ('x','y','g','k')]
    need([digest(t.tobytes())for t in (x,y,g,k)]==PROJECTION,"projection")
    body=model.read_bytes()
    need(digest(body)==SEED,"weights")
    header=body[:144]
    source=np.frombuffer(body[144:],'<f4').astype('<f8').reshape(145,19).T
    def rows(mask):
        z=m.design(m.normalize(x[mask],header),'F')
        return np.c_[z,np.ones(len(z))]
    active=np.isin(g,[2,3,4])
    designs=[('class_slice',rows(active & (g==2) & (k==1))),
             ('all_retained',rows(active)),
             ('axes',np.c_[np.r_[np.eye(144),-np.eye(144)],np.ones(288)])]
    locked=[]
    for key,h in designs:
        t=time.monotonic_ns()
        lp=logprobs(h@source.T)
        result=api.solve_observable_readout(h,lp)
        field=result.field
        candidate=field.astype('<f4').astype('<f8')
        # With supplied row means, plus the known intercept gauge, we can test file-level equivalence separately.
        restored=(field+source.mean(0,keepdims=True)).astype('<f4').astype('<f8')
        record=dict(case=key,n=len(h),solve_ns=time.monotonic_ns()-t,rank=result.diagnostics['numerical_rank'],
                    condition=float(np.linalg.cond(h)),missing=result.diagnostics['remaining_parameter_dimensions'],
                    fit=result.diagnostics['centered_log_probability_max_abs_residual'],
                    center_error=float(abs(center(source.T).T-field).max()),
                    inputs=digest(h.astype('<f8').tobytes()),full_logs=digest(lp.astype('<f8').tobytes()))
        locked.append((record,candidate,restored))
    held=np.isin(g,[5,6])
    inputs=rows(held)
    for r,a,b in locked:
        r['centered_f32']=trial(inputs,source,y[held],a,header)
        r['with_mean_f32']=trial(inputs,source,y[held],b,header)
    return dict(source=SEED,projection=PROJECTION,held=len(inputs),numpy=np.__version__,python=sys.version.split()[0],
                cases=[r for r,_,_ in locked])

if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False))
