"""Compare iteration-limited BP and the direct hidden update on new cohorts."""
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits
from hidden_terminal import BOUNDS,TRUE_W,Sample,empirical_targets,evaluate,features,fit_hidden_direct,generate,objective


def run(seed):
    train,test,truth=generate(seed,1024)
    rng=np.random.default_rng(np.random.SeedSequence([seed,54321]))
    xv=rng.uniform(-1,1,256)
    u,v=np.exp(features(xv,truth) @ TRUE_W).T[:,:,None]
    hits=rng.wald(u/v,u**2,size=(len(xv),128))
    censor=rng.exponential(1/.6,size=hits.shape)
    dev=Sample(xv,np.minimum(hits,censor),hits<=censor)
    t0=perf_counter()
    x,y,n,*_=empirical_targets(train)
    dk,dw,_=fit_hidden_direct(x,y,n)
    direct_time=perf_counter()-t0
    direct_test=evaluate(x,test,dk,dw,truth)["test_nll"]
    trace=[]
    def callback(theta):
        trace.append((theta.copy(),perf_counter()-t0))
    t0=perf_counter()
    obj=minimize(objective,np.r_[-.38,.38,np.zeros(8)],args=(train,),jac=True,callback=callback,method="L-BFGS-B",
                 bounds=[*BOUNDS,*[(-4,4)]*8],options={"ftol":1e-12,"gtol":1e-7,"maxiter":150,"maxls":40})
    total=perf_counter()-t0
    target=evaluate(x,dev,obj.x[:2],obj.x[2:].reshape(4,2),truth)["test_nll"]
    full_score=evaluate(x,test,obj.x[:2],obj.x[2:].reshape(4,2),truth)["test_nll"]
    choices=[]
    validation_cost=0.
    for budget in [5,10,20,40,80]:
        if budget>=len(trace):
            theta,clock=obj.x,total
        else:
            theta,clock=trace[budget-1]
        start=perf_counter()
        dev_nll=evaluate(x,dev,theta[:2],theta[2:].reshape(4,2),truth)["test_nll"]
        validation_cost+=perf_counter()-start
        choices.append(dict(budget=budget,fit_seconds=clock,validation_nll=dev_nll,theta=theta.tolist()))
    feasible=[c for c in choices if c["validation_nll"]<=target+.001]
    chosen=feasible[0] if feasible else dict(budget=len(trace),fit_seconds=total,validation_nll=target,theta=obj.x.tolist())
    theta=np.array(chosen["theta"])
    score=evaluate(x,test,theta[:2],theta[2:].reshape(4,2),truth)["test_nll"]
    return dict(seed=seed,direct_test_nll=direct_test,direct_seconds=direct_time,
                full_bp_test_nll=full_score,full_bp_validation_nll=target,full_bp_seconds=total,
                selected_validation_comparisons=choices.index(chosen)+1 if feasible else len(choices)+1,
                all_validation_budget_scoring_seconds=validation_cost,budget_results=choices,
                selected_budget=chosen["budget"],selected_bp_seconds=chosen["fit_seconds"],selected_bp_test_nll=score)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        rows=[run(seed) for seed in (67103,70289,73961,79193)]
    Path(__file__).with_name("budgeted_bp_results.json").write_text(json.dumps(rows,indent=2)+"\n")
    for r in rows:
        print(r["seed"],r["selected_budget"],r["direct_test_nll"]-r["full_bp_test_nll"],
              r["selected_bp_test_nll"]-r["full_bp_test_nll"],r["selected_bp_seconds"]/r["direct_seconds"])
