"""A lower-noise estimate of the delayed timing effect in the finite-signal policy."""
import json
import numpy as np
from scipy.special import softmax
from bridge import load,torch,train,token_classes,actual_scores,kernel,signal
from calibration import fit_scale,logits
from evaluate import score_row,evaluate,compare
from fusion import Solver,ROOT,choose


def repeat(model,t,centers,rng,reps):
    """Evaluation only. Monte Carlo over independent raw delayed sensor noise.

    Dropout probability is integrated exactly. Each row has its own independent
    draws. No shared noisy confusion-matrix estimates across evaluation rows.
    """
    observations = []
    for center in centers:
        raw = center+rng.normal(size=(reps,len(center)))*rng.uniform(.03,.45,(reps,1))
        observations.append(raw.astype(np.float32))
    symbols = signal(model,t,np.vstack(observations)).reshape(len(centers),reps)
    law = []
    for row in symbols:
        p = .85*np.bincount(row,minlength=65)/reps
        p[64] += .15
        law.append(p)
    return law


def experiment(n=4096,seed=7819101,reps=512,draws=512,bootstrap=2000):
    torch.set_num_threads(1)
    model = load(None)
    scale = fit_scale(model)
    actual = actual_scores(model)
    token = token_classes(model)
    laws = [kernel(model,m,draws) for m in range(4)]
    report = dict(n=n,seed=seed,draws_per_code=draws,bootstrap=bootstrap,
                  repetitions=reps,scale=scale,cohorts={})
    for h,name in enumerate(["seen","heldout"]):
        obs,y = train.dataset(n,seed+h,bool(h),"cpu")
        truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
        rng = np.random.default_rng(seed+h+11)
        first = rng.integers(4,size=n)
        second = (first+rng.integers(1,4,size=n))%4
        locked = rng.random(n)<.5
        noise = np.random.default_rng(seed+h+31)
        direct,reduced = {},{}
        targeted = 0
        for m in range(4):
            for t in range(4):
                if m==t:
                    continue
                indices = np.flatnonzero((first==m)&(second==t))
                for offset in range(0,len(indices),64):
                    ix = indices[offset:offset+64]
                    p = softmax(logits(model,m,obs[m][ix])*scale[m],1)
                    solver = Solver(p,laws[t],model.cost,token,locked[ix])
                    fixed = choose([(a.value,("follow",a)) for a in
                                    [solver.pure[ROOT],solver.pre(epoch=1),solver.pre(epoch=2)]])
                    full = solver.pre()
                    policies = {"adaptive":full,"precommit":fixed}
                    # Allocation uses only forecasts. No selection on true reward,
                    # latent truth or the actual late signal.
                    redo = np.flatnonzero(fixed.value-full.value>1e-11)
                    targeted += len(redo)
                    sym = signal(model,t,obs[t][ix])
                    base = evaluate(solver,policies,sym,truth[ix],actual)
                    for k,v in base.items():
                        if k not in direct:
                            direct[k],reduced[k] = [np.empty((n,v.shape[1])) for _ in range(2)]
                        direct[k][ix],reduced[k][ix] = v,v
                    if not len(redo):
                        continue
                    law = repeat(model,t,y[t][ix[redo]].numpy(),noise,reps)
                    for i,q in zip(redo,law,strict=True):
                        j = ix[i]
                        for k,plan in policies.items():
                            reduced[k][j] = sum(q[s]*score_row(plan,i,solver.code[i],s,truth[j],actual)
                                                for s in np.flatnonzero(q))
        report["cohorts"][name] = dict(targeted=targeted,locked=int(locked.sum()),
                                       direct=compare(direct,draws=bootstrap),
                                       integrated=compare(reduced,draws=bootstrap))
    return report


if __name__ == "__main__":
    print(json.dumps(experiment(),indent=2,allow_nan=False))
