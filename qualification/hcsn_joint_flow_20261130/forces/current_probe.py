"""Held reset and two or more controlled input levels."""
import json
import numpy as np
from scipy.optimize import least_squares
from forces import Flight,TRUTH,by_ode


def run():
    r=.47
    out=[]
    for us in ([1.25,1.25],[1.24,1.26],[.52,1.90],[.52,.80,1.25,1.90]):
        n=len(us);F=Flight([r]*n,us);noiseless,J=F.values(TRUTH)
        observed=np.array([by_ode(r,u,TRUTH)[0] for u in us])
        S=np.linalg.svd(J,compute_uv=False);fits=[];errors=[]
        test=Flight([.12,.31,.57,.72],[1.1,1.2,1.3,1.4]);truth=test.values(TRUTH)[0]
        for seed in range(81100,81200):
            # Exactly 128 independently timestamped first events in all designs.
            y=observed+np.random.default_rng(seed).normal(0,.002,size=(128//n,n)).mean(axis=0)
            opt=least_squares(lambda x:F.values(x)[0]-y,[.2,.45],jac=lambda x:F.values(x)[1],
                              bounds=([0,0],[.58,2]),gtol=1e-14,xtol=1e-14,ftol=1e-14)
            if not opt.success:raise ArithmeticError(opt.message)
            fits.append(opt.x);errors.append(float(np.sqrt(np.mean((test.values(opt.x)[0]-truth)**2))))
        theta=np.asarray(fits)
        out.append(dict(currents=us,r=r,complete_observations=128,singular_values=S.tolist(),
             rank=int(np.linalg.matrix_rank(J)),condition=float(S[0]/S[1]) if S[1]>1e-14 else None,
             ratios=(J[:,0]/-J[:,1]).tolist(),true_times=observed.tolist(),
             gain_rmse=np.sqrt(np.mean((theta-TRUTH)**2,axis=0)).tolist(),
             held_rmse_median=float(np.median(errors)),fits=theta.tolist()))
    return out
if __name__=='__main__':print(json.dumps(run(),indent=2))
