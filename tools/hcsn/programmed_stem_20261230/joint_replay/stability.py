"""Robustness of explicitly authorized parameter subspaces under output perturbation."""
from pathlib import Path
import json,tempfile,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from operator_edit import start,history,replay,recode,calibrated,target,measure,infer
def solve(a,res):
    u,s,v=np.linalg.svd(a,full_matrices=False)
    assert s[-1]>s[0]*1e-11
    return (v.T/s)@(u.T@res),s
def audit(old,native):
    stem,d=recode(old)
    exact=calibrated(old,stem,d)
    data=history(620015,[3,5,7,9]*5,'coverage')
    _,y,r,_=replay(old,native,data,1)
    x,_,_,_=replay(stem,native,data,.5)
    _,yy,rr,_=replay(old,native,history(620016,[5,11,23,47]*6,'test'),1)
    xx,_,_,_=replay(stem,native,history(620016,[5,11,23,47]*6,'test'),.5)
    t,tt=target(y,r),target(yy,rr)
    # Only weights of row 21 can be edited by this signal.
    adapted=old.readout.copy()
    adapted[:,:64]*=d
    benefit=t[:,21]-infer(x,adapted)[:,21]
    assert set(benefit)=={0.,.5}
    results={}
    for key,z,Z in [('unrestricted',x,xx),('receipt',x[:,-3:],xx[:,-3:]),
                     ('positive',((1+x[:,-3]-x[:,-2])/2)[:,None],((1+xx[:,-3]-xx[:,-2])/2)[:,None])]:
        lift=np.eye(71) if key=='unrestricted' else np.eye(71)[-3:]
        if key=='positive':lift=np.array([[.5,-.5,.5]])@lift
        assert np.array_equal(x@lift.T,z) and np.array_equal(xx@lift.T,Z)
        h,s=solve(z,np.eye(len(z)))
        A=Z@h
        a=np.max(np.abs(A).sum(axis=1))
        box=np.max(np.linalg.norm(A,axis=1))
        # An extremal audit on the query grid, never used to select coefficients.
        strongest=np.sign(A[np.abs(A).sum(1).argmax()])
        # A calibration-only perturbation, fixed independently of the query grid.
        random=np.random.default_rng(620017).choice([-1.,1.],size=len(z))
        rows={}
        for tag,noise in [('clean',strongest*0),('fixed',random),('worstOnGrid',strongest)]:
            amplitude=1e-6
            noisy=benefit+amplitude*noise
            delta=h@noisy
            w=adapted.copy()
            w[21]=(w[21].astype(float)+delta@lift).astype('f4')
            raw=measure(infer(xx,w),tt)
            float_cost=float(np.max(abs(xx@(w[21].astype(float)-adapted[21]-delta@lift))))
            exact_cost=float(np.max(abs(A@benefit-(tt[:,21]-infer(xx,adapted)[:,21]))))
            ideal=float(np.max(abs(A@(amplitude*noise))))
            if tag=='worstOnGrid':assert abs(ideal-amplitude*a)<1e-12
            assert raw['max']<=ideal+float_cost+exact_cost+1e-11
            raw.update(ideal=ideal,quantization=float_cost,coeffError=float(np.max(abs(w-exact.readout))))
            rows[tag]=raw
        results[key]=dict(cols=z.shape[1],condition=float(s[0]/s[-1]),gainInf=float(a),gainL2=float(box),
                          held=rows)
    return dict(arms=results,calibration=len(x),held=len(xx),calls=native.calls,modelActivated=False)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    with tempfile.TemporaryDirectory() as tmp:
        m,n=start(*[Path(a) for a in sys.argv[1:4]],Path(tmp))
        print(json.dumps(audit(m,n),indent=1,sort_keys=True))
