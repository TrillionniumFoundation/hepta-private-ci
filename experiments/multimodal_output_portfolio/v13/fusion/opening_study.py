"""On fresh inputs compare MAP, terminal-risk and continuation-risk initial drafts."""
import json
import numpy as np
from scipy.special import softmax
from bridge import load,train,torch,kernel,signal,token_classes,actual_scores
from calibration import fit_scale,logits
from fusion import Solver
from opening import best_draft
from evaluate import evaluate,compare


def study(n=512,seed=7815301,draws=512,bootstrap=2000):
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
        res,forecast,codes = {},{},{}
        gap = 0.
        for m in range(4):
            for t in range(4):
                if t == m:
                    continue
                indices = np.flatnonzero((first==m)&(second==t))
                for offset in range(0,len(indices),8):
                    ix = indices[offset:offset+8]
                    p = softmax(scale[m]*logits(model,m,obs[m][ix]),1)
                    args = p,laws[t],model.cost,token,locked[ix]
                    selected,v = best_draft(*args)
                    static = (p @ model.cost[0].T).argmin(1)
                    for label,c in [("map",p.argmax(1)),("draft_only",static),("adaptive",selected)]:
                        solver = Solver(*args,code=c)
                        plan = solver.pre()
                        gap = max(gap,float(abs(v[np.arange(len(c)),c]-plan.value).max()))
                        sym = signal(model,t,obs[t][ix])
                        scores = evaluate(solver,{label:plan},sym,truth[ix],actual)[label]
                        if label not in res:
                            res[label] = np.empty((n,scores.shape[1]))
                            forecast[label] = np.empty(n)
                            codes[label] = np.empty(n,dtype=int)
                        res[label][ix],forecast[label][ix],codes[label][ix] = scores,plan.value,c
        if gap > 1e-11:
            raise ArithmeticError("projection and policy mismatch")
        result = dict(locked=int(locked.sum()),max_gap=gap,overall=compare(res,draws=bootstrap))
        for k,v in result["overall"].items():
            v["predicted_ce"] = float(-.5*np.log(forecast[k].mean()))
            v["different_opening"] = int((codes[k]!=codes["adaptive"]).sum())
            v["different_locked_prefix"] = int((locked&(token[codes[k]]!=token[codes["adaptive"]])).sum())
        report["cohorts"][name] = result
    return report


if __name__ == "__main__":
    print(json.dumps(study(),indent=2,allow_nan=False))
