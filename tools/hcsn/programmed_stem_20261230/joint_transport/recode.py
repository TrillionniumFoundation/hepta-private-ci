"""Direct fixed-column writes to ephemeral F32 matrices. No optimizer or retraining."""
from coordinates import responses,require,sha
from interval import certificate
import numpy as np

def write(M,q,s,desired):
    # Ideal delta acts only in the 28 output columns. Report the actual cast residual.
    basis=q[:,32:60].astype("f8")
    old=(M.T.astype("f8")@basis).reshape(20,-1)/s
    change=(s*(desired-old)).reshape(2560,28)
    ideal=M.astype("f8")+basis@change.T
    new=ideal.astype("<f4")
    coef=(new.T.astype("f8")@basis).reshape(20,-1)/s
    return new,coef,float(np.linalg.norm(ideal-new,"fro"))

def checked_envelope(C,integer):
    err=0.
    for a,b in zip(C.ravel().tolist(),integer.ravel().tolist(),strict=True):
        p,q=a.as_integer_ratio()
        # Target is b/10. Check every effective coefficient exactly.
        require(abs(10*p-b*q)*65536<=10*q,"effective contraction error")
        err=max(err,abs(10*p-b*q)/(10*q))
    return err

def report(values,expected,beta):
    bits=(values>beta)
    margin=(values-beta)*expected
    return dict(mismatches=int((bits!=(expected>0)).sum()),
                min_margin=float(margin.min()),ties=int((values==beta).sum()))

def evaluate(work,layout,raw,expected,physical):
    from joint_portable.kernels import load
    _,_,q,_,_=load("10")
    output={"analytic":certificate()}
    lags=(0.,.35,.7,1.,1.5,2.,8.,64.)
    clock={v:responses(layout,v) for v in lags}
    beta=1/256
    for tag in ("parent","linked"):
        old=(work/"signal"/tag/"source34.f32").read_bytes()
        require(sha(old)==physical[tag]["matrix"])
        M=np.frombuffer(old,"<f4").reshape(2560,2560)
        P=expected[tag].reshape(20,-1)
        pos=(P>0).sum(axis=0)
        constant=pos==0
        require(not (pos==20).any(),"all positive needs a different intercept")
        mixed=~constant
        integer=10*P-(pos-10)[None,:]
        require(not integer.sum(axis=0).any() and not integer[:,constant].any())
        matrix,C,roundoff=write(M,q,layout.scale,integer/10)
        err=checked_envelope(C,integer)
        z=dict(matrix_f32_sha256=sha(matrix.tobytes()),
               changed_f32=int((M!=matrix).sum()),cast_fro=roundoff,
               effective_max_error=err,all_negative_columns=int(constant.sum()),
               mixed_columns=int(mixed.sum()),times=[])
        for t,U in clock.items():
            s=U@C
            base=report(U@raw[tag],P,0)
            naive=report(s,P,0)
            revised=report(s,P,beta)
            if t<=2:
                require(revised["mismatches"]==0 and revised["min_margin"]>.0023)
                require(report(s[:,mixed],P[:,mixed],0)["mismatches"]==0)
            z["times"].append(dict(lag=t,prior=base,centered=naive,shared_threshold=revised))
        # A nonuniform per-coordinate schedule. Use all 257 deterministic grid
        # values, not an inferred real-time delay or a task-specific cue.
        rows,cols=np.indices(P.shape)
        group=(31*rows+19*cols)%257
        out=np.empty(P.shape)
        baseline=np.empty(P.shape)
        for j in range(257):
            ix=np.nonzero(group==j)
            u=responses(layout,j/128.)
            out[ix]=(u[ix[0]]*C[:,ix[1]].T).sum(axis=1)
            baseline[ix]=(u[ix[0]]*raw[tag][:,ix[1]].T).sum(axis=1)
        z["grid"]=dict(prior=report(baseline,P,0),centered=report(out,P,0),
                       shared_threshold=report(out,P,beta))
        require(z["grid"]["shared_threshold"]["mismatches"]==0)
        z["verified_unchanged_original"]=sha((work/"signal"/tag/"source34.f32").read_bytes())==physical[tag]["matrix"]
        require(z["verified_unchanged_original"])
        output[tag]=z
    return output
