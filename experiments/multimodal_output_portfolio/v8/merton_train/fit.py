"""Recovery in the known three-state simulator. No natural data or media claims."""
from functools import lru_cache
import json

import numpy as np
from scipy.optimize import least_squares,minimize
import encoder as e
import independent as ref

STEPS=32
HOLDOUT=24
SEED=288427


def teacher(obs):
    # Independent high-accuracy ODE + fresh KKT linear systems.
    return np.array([ref.solution(e.TRUE,x)[0][0] for x in obs])


def spectrum(D):
    s=np.linalg.svd(D,compute_uv=False)
    return dict(singular=s.tolist(),rank=int(np.sum(s>1e-9)))


def identify(theta,obs,truth):
    env=e.encode(theta,obs)
    y=e.integrate(theta,obs,truth,128,raw=True)
    _,s,_,_=e.summarize(env,truth,y)
    u=y[:,0]
    a,B,_=e.best(env,u[:,:,0])
    _,qa=e.matrix(env,a)
    d=e.action_sensitivity(env,u,a,B,qa)
    assert not d[...,:3].any()
    return dict(value=spectrum(s),first_action=spectrum(d.reshape(-1,8)),
                cross_terms=float(np.max(abs(s.T@s-np.diag(np.diag(s.T@s))))))


def fit():
    rng=np.random.default_rng(SEED)
    obs=e.WALSH
    test=rng.uniform(-1,1,size=(HOLDOUT,4))
    truth=e.encode(e.TRUE,obs)
    ext=e.encode(e.TRUE,test)
    exact=teacher(obs)
    target=teacher(test)
    data=exact+.0005*rng.standard_normal(len(exact))
    base=np.zeros(8)
    @lru_cache(maxsize=32)
    def calc(t):
        return e.integrate(np.array(t),obs,truth,STEPS)
    optimum=calc(tuple(e.TRUE))[2]
    def assess(p):
        values,jac,actual,grad=e.integrate(p,test,ext,192)
        fine=e.integrate(e.TRUE,test,ext,192)[2]
        return dict(parameters=p.tolist(),max_parameter=float(max(abs(p-e.TRUE))),
                    dynamic_parameter_error=float(max(abs(p[3:]-e.TRUE[3:]))),
                    held_value_rmse=float(np.sqrt(np.mean((values-target)**2))),
                    held_policy_gap=float(np.mean(fine-actual)),
                    held_target_discretization=float(max(abs(target-fine))))
    def value_fit(y):
        trace=[]
        def fun(t):
            value,g,_,_=calc(tuple(t))
            loss=value-y
            trace.append(float(loss@loss/len(y)))
            return loss
        result=least_squares(fun,base,jac=lambda t:calc(tuple(t))[1],bounds=(-.95,.95),
                 ftol=1e-13,gtol=1e-13,xtol=1e-13,max_nfev=50)
        assert result.success
        return dict(**assess(result.x),evaluations=int(result.nfev),mse=trace,
                    gradient_norm=float(np.linalg.norm(result.grad)))
    def policy_fit(start):
        trace=[]
        def obj(t):
            _,_,v,g=calc(tuple(t))
            trace.append(float(np.mean(optimum-v)))
            return trace[-1],-g.mean(0)
        result=minimize(obj,start,jac=True,bounds=[(-.95,.95)]*8,method='L-BFGS-B',
                        options=dict(gtol=2e-11,ftol=1e-15,maxiter=100))
        assert result.success and np.array_equal(result.x[:3],start[:3])
        return dict(**assess(result.x),initial=start.tolist(),evaluations=int(result.nfev),
                    policy_regret=trace,gradient_norm=float(np.linalg.norm(result.jac)))
    known=identify(e.TRUE,obs,truth)
    initial=identify(base,obs,truth)
    assert initial['value']['rank']==known['value']['rank']==8
    assert initial['first_action']['rank']==known['first_action']['rank']==5
    direct=value_fit(exact)
    noisy=value_fit(data)
    real=policy_fit(base)
    alternate=policy_fit(np.array([-.62,.63,-.5,0.,0.,0.,0.,0.]))
    assert direct['max_parameter']<1e-5
    assert max(real['dynamic_parameter_error'],alternate['dynamic_parameter_error'])<1e-5
    assert real['policy_regret']==alternate['policy_regret']
    return dict(truth=e.TRUE.tolist(),walsh_targets=exact.tolist(),noise_sd=.0005,
                random_seed=SEED,holdout=HOLDOUT,training_grid=STEPS,
                identification_zero=initial,identification_true=known,
                initial=assess(base),values=direct,noisy=noisy,
                policy=real,alternate=alternate)


if __name__=='__main__':
    print(json.dumps(fit(),indent=2,allow_nan=False))
