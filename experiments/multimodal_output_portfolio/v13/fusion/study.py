"""Four-slot paired comparison, frozen checkpoint and independently sampled rows."""
import json
import numpy as np
from bridge import encode,signal,kernel,token_classes,actual_scores,load,train,torch
from fusion import Solver
from evaluate import evaluate,compare


def study(draws=512, n=2048, seed=7813031, read_fee=0., reset_fee=0., bootstrap=2000):
    torch.set_num_threads(1)
    g = load(None)
    actual = actual_scores(g)
    token = token_classes(g)
    laws = [kernel(g,m,draws) for m in range(4)]
    report = dict(n=n,seed=seed,draws_per_code=draws,read_fee=read_fee,
                  reset_fee=reset_fee,bootstrap=bootstrap,cohorts={})
    for h,name in enumerate(["seen","heldout"]):
        obs,y = train.dataset(n,seed+h,bool(h),"cpu")
        truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
        rng = np.random.default_rng(seed+h+11)
        first = rng.integers(4,size=n)
        second = (first+rng.integers(1,4,size=n))%4
        # Independently assigned ordered pairs and locks, for paired row bootstrap.
        locked = rng.random(n)<.5
        cohort = dict(locked=int(locked.sum()))
        report["cohorts"][name] = cohort
        res = {}
        expected = {}
        for m in range(4):
            for t in range(4):
                if t == m:
                    continue
                indices = np.flatnonzero((first==m)&(second==t))
                for offset in range(0,len(indices),64):
                    ix = indices[offset:offset+64]
                    p = encode(g,m,obs[m][ix])
                    sol = Solver(p,laws[t],g.cost,token,locked[ix],read_fee,reset_fee)
                    policies = sol.policies()
                    # No evaluator targets or realized delayed symbols during planning.
                    sym = signal(g,t,obs[t][ix])
                    scores = evaluate(sol,policies,sym,truth[ix],actual)
                    for label,score in scores.items():
                        if label not in res:
                            res[label] = np.empty((n,score.shape[1]))
                            expected[label] = np.empty(n)
                        res[label][ix] = score
                        expected[label][ix] = policies[label].value
        for label in expected:
            if np.any(expected["adaptive"]>expected[label]+1e-11):
                raise ArithmeticError("model-based dominance "+label)
        cohort["predicted_ce"] = {k:float(-.5*np.log(v.mean())) for k,v in expected.items()}
        cohort["strict_vs_precommit"] = int(np.sum(expected["adaptive"]<expected["precommit"]-1e-11))
        cohort["overall"] = compare(res,draws=bootstrap)
        cohort["by_lock"] = {}
        for condition,label in [(locked,"locked"),(~locked,"free")]:
            keys = ("pure","retry_review","precommit","adaptive")
            cohort["by_lock"][label] = compare({k:res[k][condition] for k in keys},draws=bootstrap)
    return report


if __name__ == "__main__":
    print(json.dumps(study(),indent=2,allow_nan=False))
