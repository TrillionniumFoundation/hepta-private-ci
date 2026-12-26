"""Frozen equal-information optimizer panel for the persistent Call/Put force model."""
import os
for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[name]="1"
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
from time import perf_counter,process_time
import numpy as np
import scipy
from scipy.optimize import minimize
import torch
from coupled import CoupledWrite,Grid,Observation,load_curves
from torch_backend import TorchCoupled,parity

HERE=Path(__file__).resolve().parent
P=json.loads((HERE/"PROTOCOL.json").read_text())
CURVES=load_curves()
TRUTH=np.array(P["truth"])


def model(data):
    return CoupledWrite(data,Grid(**P["grid"]),CURVES,lam=P["ridge"],memory=P["memory"])


def generate(seed,n):
    rng=np.random.default_rng(seed)
    features=np.concatenate((np.ones((n,P["steps"],1)),rng.uniform(-.35,.35,(n,P["steps"],2))),axis=-1)
    durations=rng.uniform(.12,.6,(n,P["steps"]))
    symbols=2*rng.integers(0,2,(n,P["steps"]+1))-1
    unlabeled=Observation(features,durations,symbols,np.ones(n))
    values,_,_=model(unlabeled).state(TRUTH)
    probability=values[:,1,:].sum(axis=1)/values.sum(axis=(1,2))
    labels=np.where(rng.random(n)<probability,1.,-1.)
    return Observation(features,durations,symbols,labels)


class BudgetStop(RuntimeError):
    pass


class Budget:
    def __init__(self, current):
        self.model=current
        self.start,self.cpu=perf_counter(),process_time()
        self.calls,self.q_calls,self.best,self.theta=0,0,float("inf"),None
        self.history=[]

    def guard(self, filtering=True):
        if filtering and self.calls>=P["max_full_filter_calls"]:
            raise BudgetStop("full_filter_cap")
        if perf_counter()-self.start>=P["max_train_seconds"]:
            raise BudgetStop("training_wall_cap")

    def evaluate(self, function, weights, kind):
        self.guard()
        result=function(weights)
        self.calls+=1
        if kind=="counts":
            value=float(-np.log(result["evidence"]).sum()+.5*self.model.lam*np.dot(weights,weights))
        else:
            value=float(result[0] if kind=="gradient" else result)
        if value<self.best:
            self.best,self.theta=value,np.array(weights,copy=True)
        self.history.append(dict(call=self.calls,kind=kind,objective=value,best_objective=self.best,
                                 seconds=perf_counter()-self.start))
        return result

    def conditional(self,function,weights,counts):
        self.guard(False)
        self.q_calls+=1
        return function(weights,counts)


def fit_one(data,method,initial):
    start=perf_counter()
    current=model(data)
    backend=TorchCoupled(current) if method=="torch_lbfgsb" else current
    objective,counts,surrogate=current.objective,current.source_counts,current.surrogate
    tracker=Budget(current)
    setup=tracker.start-start
    weights=np.array(initial,dtype=float)
    lower,upper=np.array(P["lower"]),np.array(P["upper"])
    iterations,status,updates=0,"outer_iteration_cap",[]
    try:
        if method=="source_em":
            current.objective=lambda w:tracker.evaluate(objective,w,"value")
            current.source_counts=lambda w:tracker.evaluate(counts,w,"counts")
            current.surrogate=lambda w,c:tracker.conditional(surrogate,w,c)
            for _ in range(P["max_outer_iterations"]):
                weights,audit=current.em_step(weights,lower,upper,**P["conditional_mstep"])
                updates.append(audit)
                iterations+=1
        else:
            iterations=None
            function=backend.evaluate if method=="torch_lbfgsb" else backend.objective_gradient
            answer=minimize(lambda w:tracker.evaluate(function,w,"gradient"),weights,jac=True,
                method="L-BFGS-B",bounds=list(zip(lower,upper)),
                options={**P["lbfgsb"],"maxiter":P["max_outer_iterations"]})
            iterations,status=int(answer.nit),str(answer.message)
    except BudgetStop as stop:
        status=str(stop)
    if tracker.theta is None:
        raise RuntimeError("no completed in-budget likelihood evaluation")
    return dict(method=method,parameters=tracker.theta.tolist(),objective=tracker.best,
        full_filter_calls=tracker.calls,conditional_q_calls=tracker.q_calls,
        training_seconds=perf_counter()-tracker.start,training_cpu_seconds=process_time()-tracker.cpu,
        setup_seconds=setup,iterations=iterations,status=status,history=tracker.history,updates=updates)


def score(current,weights):
    value,_,_=current.state(weights)
    raw=value[:,1,:].sum(axis=1)
    evidence=raw/value.sum(axis=(1,2))
    probability=np.where(current.labels==1,evidence,1-evidence)
    return dict(nll=float(-np.log(evidence).mean()),raw_nll=float(-np.log(raw).mean()),
        brier=float(np.mean((probability-(current.labels==1))**2)),
        accuracy=float(np.mean((probability>=.5)==(current.labels==1))),
        drift_rmse=float(np.sqrt(np.mean((current.drift(weights)-current.drift(TRUTH))**2))))


def digest(data):
    result=hashlib.sha256()
    for value in (data.features,data.durations,data.symbols,data.labels):
        a=np.asarray(value)
        result.update(str((a.shape,a.dtype.str)).encode())
        result.update(a.tobytes())
    return result.hexdigest()


def persist(path,report):
    temporary=path.with_suffix(path.suffix+".tmp")
    temporary.write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    temporary.replace(path)


def run(path):
    if path.exists():
        raise FileExistsError("fresh panel output required")
    affinity=sorted(os.sched_getaffinity(0))
    if 3 not in affinity:
        raise RuntimeError("declared CPU3 unavailable")
    os.sched_setaffinity(0,{3})
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    report=dict(schema="hepta.hcsn.coupled-force.optimizer-panel.v1",status="running",
        protocol=P,synthetic_only=True,rows=[],designs=[],
        environment=dict(executable=sys.executable,python=sys.version,numpy=np.__version__,
            scipy=scipy.__version__,torch=torch.__version__,platform=platform.platform(),
            original_affinity=affinity,selected_affinity=sorted(os.sched_getaffinity(0)),threads=1),
        source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [HERE/n for n in ["fit.py","coupled.py","torch_backend.py","CURVES.json","PROTOCOL.json","check_coupled.py"]]})
    report["torch_parity"]=parity(model(generate(2026122583,8)),np.array(P["lower"]),np.array(P["upper"]))
    persist(path,report)
    for n in P["train_sizes"]:
        for seed in P["seeds"]:
            datasets=[generate(seed+offset,size) for offset,size in [(0,n),(1000,P["validation_size"]),(2000,P["test_size"])]]
            validation,test=[model(data) for data in datasets[1:]]
            order=np.random.default_rng(seed+n).permutation(P["methods"]).tolist()
            report["designs"].append(dict(seed=seed,n=n,data_sha256=[digest(d) for d in datasets],method_order=order))
            for initial in P["initializations"]:
                for method in order:
                    try:
                        row=fit_one(datasets[0],method,initial["parameters"])
                        scoring=perf_counter()
                        weights=np.array(row["parameters"])
                        row.update(validation=score(validation,weights),test=score(test,weights),
                            parameter_error=float(np.linalg.norm(weights-TRUTH)))
                        row["scoring_seconds"]=perf_counter()-scoring
                    except Exception as error:
                        row=dict(method=method,status="failed",error_type=type(error).__name__,error=str(error))
                    row.update(seed=seed,n=n,initialization=initial["name"])
                    report["rows"].append(row)
                    persist(path,report)
                    print(json.dumps({k:row[k] for k in ["n","seed","initialization","method","status","objective",
                        "training_seconds","training_cpu_seconds","full_filter_calls","conditional_q_calls","test","error"]
                        if k in row}),flush=True)
    report["status"]="passed" if all(row["status"]!="failed" for row in report["rows"]) else "failed"
    persist(path,report)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    run(args.out)
