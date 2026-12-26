"""Stress test: three initial inputs and the fourth delivered on demand."""
import json
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp,softmax
from bridge import (WIDTH,torch,train,load,start_policy,token_classes,signal,kernel,actual_scores)
from evaluate import evaluate,compare
from fusion import Solver,ROOT,GRAPH,IDX,choose,attempt,execute


@torch.no_grad()
def profile(model,inputs):
    if len(inputs)!=4:
        raise ValueError("expected four sensor slots")
    n = len(inputs[0])
    raw = [torch.as_tensor(a,dtype=torch.float32) for a in inputs]
    if any(x.shape!=(n,width) or not x.isfinite().all() for x,width in zip(raw,WIDTH)):
        raise ValueError("sensor dimensions or values")
    return model.network.net(raw,model.network.tables).double().numpy()


def shared_scale(model):
    obs,_,truth = train.make("select")
    rows = [profile(model,obs)]
    for m in range(4):
        initial = list(obs)
        initial[m] = torch.zeros_like(initial[m])
        rows.append(profile(model,initial))
    z = np.vstack(rows)
    z = z-z[np.arange(len(z)),np.tile(truth.numpy(),5),None]
    result = minimize_scalar(lambda a:logsumexp(a*z,1).mean(),bounds=(.1,5.),method="bounded")
    if not result.success:
        raise ArithmeticError(result)
    return float(result.x)


def run_four(model,scale,initial,t,delayed_reader,law,service,locked=False,
             optimize_opening=False,guard=None,**fees):
    if len(initial)!=4 or t not in range(4) or initial[t] is not None:
        raise ValueError("the delayed slot must remain empty until paid")
    raw = [np.zeros((1,width),np.float32) if x is None else np.asarray(x)[None]
           for x,width in zip(initial,WIDTH)]
    p = softmax(scale*profile(model,raw),1)
    solver = start_policy(model,p,law,locked,optimize_opening,fees)
    def read():
        raw[t] = np.asarray(delayed_reader())[None]
        return int(signal(model,t,raw[t])[0])
    def refine(state,retry):
        posterior = softmax(scale*profile(model,raw),1)
        fitted = Solver(posterior,np.ones((64,1)),model.cost,token_classes(model),[locked],
                        code=solver.code,**fees)
        return fitted.buy(state,retry)[1][1]
    return execute(solver.pre(),0,int(solver.code[0]),model.decoder,service,read,
                   locked,65,refine,guard)


def remaining(solver,horizon):
    """Optimal generation after moving the fourth read ahead of the draft."""
    plans = {}
    for state,edges in GRAPH.items():
        depth = sum(map(sum,state))
        if depth>horizon:
            continue
        options = [(solver.prior[:,IDX[state[0]]],("commit",))]
        if depth<horizon:
            for m,p,y,z in edges:
                options.append(attempt(m,p,plans[y],plans[z]))
        plans[state] = choose(options)
    return plans[ROOT]


def study(n=2048,seed=7821003,draws=512,bootstrap=2000):
    torch.set_num_threads(1)
    model = load(None)
    scale = shared_scale(model)
    token,actual = token_classes(model),actual_scores(model)
    laws = [kernel(model,t,draws) for t in range(4)]
    report = dict(n=n,seed=seed,scale=scale,draws_per_code=draws,bootstrap=bootstrap,cohorts={})
    for h,name in enumerate(["seen","heldout"]):
        obs,y = train.dataset(n,seed+h,bool(h),"cpu")
        truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
        rng = np.random.default_rng(seed+h+11)
        late = rng.integers(4,size=n)
        locked = rng.random(n)<.5
        res = {}
        for t in range(4):
            indices = np.flatnonzero(late==t)
            for offset in range(0,len(indices),64):
                ix = indices[offset:offset+64]
                raw = [x[ix] if m!=t else torch.zeros((len(ix),WIDTH[m])) for m,x in enumerate(obs)]
                p = softmax(scale*profile(model,raw),1)
                sol = Solver(p,laws[t],model.cost,token,locked[ix])
                policies = sol.policies()
                chosen = {k:policies[k] for k in ("pure","precommit","retry_review","always_1","adaptive")}
                # Only rollouts that pay for the read can follow the richer posterior.
                raw[t] = obs[t][ix]
                sym = signal(model,t,raw[t])
                post = softmax(scale*profile(model,raw),1)
                revised = Solver(post,np.ones((64,1)),model.cost,token,locked[ix],code=sol.code)
                scores = evaluate(sol,chosen,sym,truth[ix],actual,revised)
                # These reference policies change availability or the public release
                # time. They are not members of the fixed-release feasible set.
                early = Solver(post,np.ones((64,1)),model.cost,token,locked[ix])
                refs = {"all_free":early.pure[ROOT],"paid_early":remaining(early,3),
                        "wait_then_read":remaining(early,2)}
                other = evaluate(early,refs,sym,truth[ix],actual)
                for k,overhead in [("paid_early",1),("wait_then_read",2)]:
                    other[k][:,2] = 1.
                    other[k][:,7] += overhead
                scores.update(other)
                for k,v in scores.items():
                    if k not in res:
                        res[k] = np.empty((n,v.shape[1]))
                    res[k][ix] = v
        report["cohorts"][name] = dict(locked=int(locked.sum()),overall=compare(res,draws=bootstrap))
    return report


if __name__ == "__main__":
    print(json.dumps(study(),indent=2,allow_nan=False))
