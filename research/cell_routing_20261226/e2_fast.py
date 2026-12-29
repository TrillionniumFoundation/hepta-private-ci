"""A matched, three-way risk comparison retaining every measured run."""
from pathlib import Path
from statistics import median
import sys
import time
import numpy as np
import torch
from e2_cache import load,initial,requests,InitialStatePortfolio,rollout,check,sha,SEEDS,WIDTH,TOL,L2
from e2_compare import crosscheck,evaluate,put
from e2_compact import compact
from e2_newton import solve


ORDER = ("tilt","newton","white")


def prepare(seed,train,dev):
    model = InitialStatePortfolio(train[0].shape[-1],WIDTH,seed).double()
    init = initial(model)
    begin = time.perf_counter_ns()
    old = rollout(model,train)
    elapsed = time.perf_counter_ns()-begin
    begin = time.perf_counter_ns()
    tab = compact(old)
    dt = time.perf_counter_ns()-begin
    test = rollout(model,dev)
    fits = {m:[] for m in ("mean",*ORDER)}
    learned = {}
    def fit(m):
        w,t = solve(tab,init,m)
        fits[m].append(t)
        if m in learned:
            check(torch.equal(w,learned[m]),"weight repeat")
        learned[m] = w
        print(seed,m,t,flush=True)
    fit("mean")
    for j in range(3):
        for m in ORDER[j:]+ORDER[:j]:
            fit(m)
    items = {}
    for m,w in learned.items():
        eta = int(m!="mean")
        audit = crosscheck(model,train,old,w,eta)
        check((audit["autograd_norm"]<=TOL)==(fits[m][0]["status"]=="precision"),"threshold")
        items[m] = dict(runs=fits[m],median_ns=median(x["ns"] for x in fits[m]),
                        train_audit=audit,evaluation=evaluate(model,dev,test,w,eta),
                        digest=sha(w.contiguous().numpy().astype("<f8").tobytes()))
    return dict(seed=seed,rollout_ns=elapsed,compact_ns=dt,methods=items,
                original_shape=list(old.x.shape),shape=list(tab.x.shape))


def run(archive,dest):
    out = Path(dest)
    out.mkdir()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    model = InitialStatePortfolio(3,2,202).double()
    train = requests(np.random.default_rng(202).normal(size=(2,4,3)))
    tab = compact(rollout(model,train))
    for m in ("mean",*ORDER):
        solve(tab,initial(model),m)
    train,dev,data = load(archive)
    results = dict(archive=data,torch=torch.__version__,numpy=np.__version__,
                   tolerance=TOL,l2=L2,test_used=False,active=False,seeds=[])
    for seed in SEEDS:
        report = prepare(seed,train,dev)
        results["seeds"].append(report)
        put(out/f"{seed}.json",report)
    put(out/"e2_compact.json",results)


if __name__=="__main__":
    run(*sys.argv[1:])
