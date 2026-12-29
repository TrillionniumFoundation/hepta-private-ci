"""Compare direct and reverse-mode updates for the same frozen E2 readout."""
import json
from pathlib import Path
import statistics
import sys
import time
import numpy as np
import torch
from e2_cache import (load,check,initial,assign,rollout,requests,manual,terms,
                      InitialStatePortfolio,PATHS,root_loss,feature_loss,sha,C,SEEDS,WIDTH,TOL,L2)
from e2_solve import solve

KINDS = ("direct","adam","lbfgs")


def crosscheck(model,train,cache,w,eta):
    # Re-run E2's implementation, including actor and all selected actions.
    assign(model,w)
    costs,lp,_ = model.costs(*train,C)
    q = [v for head in model.readouts for v in (head.weight,head.bias)]
    actual = root_loss(costs,lp,eta)+(L2/2)*sum(v.square().sum() for v in q)
    grads = torch.autograd.grad(actual,q)
    g = torch.stack([torch.column_stack([a,b]).T for a,b in zip(grads[::2],grads[1::2],strict=True)])
    v,gg,_ = manual(cache,w,eta)
    error = abs(float(v-actual.detach()))
    gradient = float((g-gg).abs().max())
    check(max(error,gradient)<1.e-10, "original E2 disagreement")
    return dict(value_error=error,grad_error=gradient,autograd_norm=float(g.norm()))


@torch.no_grad()
def evaluate(model,z,cache,w,eta):
    assign(model,w)
    risk = float(terms(cache,w,eta)[0])
    costs,lp,_ = model.costs(*z,C)
    check(abs(float(root_loss(costs,lp,eta))-risk)<1.e-10, "evaluation")
    values,obs = z
    greedy = []
    counts = [0,0,0]
    for i in range(len(values)):
        batch,mode = values[i:i+1],obs[i:i+1]
        out,actions = model.run(batch,mode)
        v = float(feature_loss(out,batch,mode))+C*len(actions)
        check(abs(v-float(costs[i,PATHS.index(actions)]))<1.e-10, "rollout")
        counts[len(actions)] += 1
        greedy.append(v)
    return dict(root_loss=risk,greedy_cost=statistics.mean(greedy),counts=counts)


def invariance(model,z,cache):
    x,m = z
    altered = x.clone()
    unseen = torch.arange(4)[None,:]!=m[:,None]
    altered[unseen] += 123.
    other = rollout(model,(altered,m))
    check(torch.equal(other.log_weights,cache.log_weights) and torch.equal(other.x,cache.x),
          "unobserved features changed dynamics")
    check(not torch.equal(cache.y,other.y), "perturbation")


def experiment(train,dev,seed,rounds=3):
    model = InitialStatePortfolio(train[0].shape[-1],WIDTH,seed).double()
    init = initial(model)
    started = time.perf_counter_ns()
    cache = rollout(model,train)
    feature_ns = time.perf_counter_ns()-started
    test = rollout(model,dev)
    invariance(model,train,cache)
    records = []
    for eta in (0,1):
        fits = {kind:[] for kind in KINDS}
        weights = {}
        for i in range(rounds):
            for kind in KINDS[i:]+KINDS[:i]:
                w,item = solve(cache,init,eta,kind)
                fits[kind].append(item)
                if kind in weights:
                    check(torch.equal(weights[kind],w),"repeat changed weights")
                weights[kind] = w
                print(seed,eta,i,kind,item["status"],item["updates"],item["ns"],flush=True)
        weights.update(initial=init,zero=torch.zeros_like(init))
        results = {}
        for name,w in weights.items():
            check(torch.isfinite(w).all(),"weights")
            audit = crosscheck(model,train,cache,w,eta)
            val = evaluate(model,dev,test,w,eta)
            item = dict(train_audit=audit,evaluation=val,
                        weights_sha=sha(w.contiguous().numpy().astype("<f8").tobytes()))
            if name in fits:
                runs = fits[name]
                item.update(runs=runs,median_ns=statistics.median(r["ns"] for r in runs))
                check((audit["autograd_norm"]<=TOL)==(runs[0]["status"]=="precision"),"grade")
            results[name] = item
        records.append(dict(eta=eta,methods=results))
    return dict(seed=seed,prepared_ns=feature_ns,records=records,hidden_invariant=True)


def warmup():
    # Initialize kernels and optimizers on a disjoint deterministic fixture.
    z = requests(np.random.default_rng(202).normal(size=(2,4,3)))
    m = InitialStatePortfolio(3,2,202).double()
    bank = rollout(m,z)
    w = initial(m)
    for kind in KINDS:
        solve(bank,w,1,kind)


def run(archive,destination):
    check(__debug__, "assertions disabled")
    out = Path(destination)
    out.mkdir()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    warmup()
    train,dev,bank = load(archive)
    report = dict(archive=bank,torch=torch.__version__,numpy=np.__version__,
                  source_scope="parallel text only",width=WIDTH,step=C,l2=L2,tolerance=TOL,
                  fixed_paths=len(PATHS),test_used=False,active=False,seeds=[])
    print(bank,flush=True)
    for seed in SEEDS:
        row = experiment(train,dev,seed)
        report["seeds"].append(row)
        put(out/f"{seed}.json",row)
    put(out/"e2_solve.json",report)


def put(path,data):
    with path.open("x") as f:
        json.dump(data,f,sort_keys=True,separators=(",",":"),allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    run(*sys.argv[1:])
