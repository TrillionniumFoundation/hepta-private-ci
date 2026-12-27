"""Refit scalar precision on V12 selection rows, then use the actual delayed likelihood."""
import json
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp, softmax
from bridge import load,train,torch,signal,kernel,token_classes,actual_scores,WIDTH,start_policy
from fusion import Solver,execute,ROOT
from evaluate import evaluate,compare


@torch.no_grad()
def logits(model,m,raw):
    x = [torch.zeros((len(raw),d)) for d in WIDTH]
    x[m] = torch.as_tensor(raw,dtype=torch.float32)
    if x[m].shape != (len(raw),WIDTH[m]) or not x[m].isfinite().all():
        raise ValueError("malformed sensor")
    return model.network.net(x,model.network.tables).double().numpy()


def fit_scale(model):
    obs,_,truth = train.make("select")
    scale = []
    for m in range(4):
        z = logits(model,m,obs[m])
        z = z-z[np.arange(len(z)),truth.numpy(),None]
        def nll(a):
            return logsumexp(z*a,axis=1).mean()
        result = minimize_scalar(nll,bounds=(.1,5.),method="bounded")
        if not result.success:
            raise ArithmeticError(result)
        scale.append(float(result.x))
    return scale


def run_refined(model,scale,m,initial,t,delayed_reader,law,attempt,locked=False,optimize_opening=False,guard=None,**fees):
    """Causal raw-reader interface. Refinement has no access to undelivered sensors."""
    if m == t or m not in range(4) or t not in range(4):
        raise ValueError("expected two distinct sensors")
    z = scale[m]*logits(model,m,np.asarray(initial)[None])
    token = token_classes(model)
    solver = start_policy(model,softmax(z,1),law,locked,optimize_opening,fees)
    observed = []
    def read():
        raw = np.asarray(delayed_reader())[None]
        observed.append(scale[t]*logits(model,t,raw))
        return int(observed[0].argmax()) if np.any(raw) else 64
    def refine(state,retry):
        p = softmax(z+observed[0],1)
        posterior = Solver(p,np.ones((64,1)),model.cost,token,[locked],code=solver.code,**fees)
        return posterior.buy(state,retry)[1][1]
    return execute(solver.pre(),0,int(solver.code[0]),model.decoder,attempt,read,locked,65,refine,guard)


def confirm(n=2048,seed=7814131,draws=512,bootstrap=2000):
    torch.set_num_threads(1)
    model = load(None)
    scale = fit_scale(model)
    actual = actual_scores(model)
    token = token_classes(model)
    laws = [kernel(model,m,draws) for m in range(4)]
    report = dict(n=n,seed=seed,draws_per_code=draws,bootstrap=bootstrap,scale=scale,cohorts={})
    for h,name in enumerate(["seen","heldout"]):
        obs,y = train.dataset(n,seed+h,bool(h),"cpu")
        truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
        rng = np.random.default_rng(seed+h+11)
        first = rng.integers(4,size=n)
        second = (first+rng.integers(1,4,size=n))%4
        locked = rng.random(n)<.5
        summary = dict(locked=int(locked.sum()))
        report["cohorts"][name] = summary
        runs = {}
        nll = np.empty((n,2))
        for m in range(4):
            for t in range(4):
                if t == m:
                    continue
                indices = np.flatnonzero((first==m)&(second==t))
                for offset in range(0,len(indices),64):
                    ix = indices[offset:offset+64]
                    z = logits(model,m,obs[m][ix])
                    for j,a in enumerate([1.,scale[m]]):
                        nll[ix,j] = logsumexp(z*a,1)-z[np.arange(len(ix)),truth[ix]]*a
                    def plan(a,fees=(0.,0.)):
                        return Solver(softmax(z*a,1),laws[t],model.cost,token,locked[ix],*fees)
                    raw, calibrated = plan(1.),plan(scale[m])
                    fee = (.01,.04)
                    costly = plan(scale[m],fee)
                    coarse = {"uncalibrated":raw.pre()}
                    policies = calibrated.policies()
                    charged = {"adaptive":costly.pre(),"pure":costly.pure[ROOT]}
                    # The scoring harness batches counterfactual measurements; none
                    # enter the above pre-read decisions or the causal reader API.
                    sym = signal(model,t,obs[t][ix])
                    post = softmax(scale[m]*z+scale[t]*logits(model,t,obs[t][ix]),1)
                    def refine(fees=(0.,0.)):
                        return Solver(post,np.ones((64,1)),model.cost,token,locked[ix],
                                      *fees,code=calibrated.code)
                    def score(solver,ps,posterior=None):
                        return evaluate(solver,ps,sym,truth[ix],actual,posterior)
                    full = score(calibrated,{k:policies[k] for k in
                                 ("adaptive","pure","precommit","retry_review","always_1")},refine())
                    full.update(score(raw,coarse))
                    full.update(score(calibrated,{"calibrated_coarse":policies["adaptive"]}))
                    for title,vals in [("main",full),("fees_01_04",score(costly,charged,refine(fee)))]:
                        dst = runs.setdefault(title,{})
                        for k,v in vals.items():
                            if k not in dst:
                                dst[k] = np.empty((n,v.shape[1]))
                            dst[k][ix] = v
        summary["nll_before_after"] = nll.mean(0).tolist()
        for label,res in runs.items():
            summary[label] = compare(res,draws=bootstrap)
    return report


if __name__ == "__main__":
    print(json.dumps(confirm(),indent=2,allow_nan=False))
