"""Fit then seal explicit query-readout diagnostics without hidden training."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(HERE.parent))
from model import Network
from experiment import SEEDS, checked

CONTROL = HERE.parent/"readout_controls/run.py"
spec = importlib.util.spec_from_file_location("sealed_head_controls",CONTROL)
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)
digest,read,write = control.digest,control.read,control.write
ARMS = ("hcsn","tanh_state_matched")
METHODS = ("linear","query_linear","query_interaction")


def design(features, query, method):
    if not np.all(np.isin(query,[-1.,1.])):
        raise ValueError("binary query required by this diagnostic")
    blocks = [features]
    if method == "query_interaction":
        blocks.append(features*query[:,None])
    regularized = sum(b.shape[1] for b in blocks)
    if method != "linear":
        blocks.append(query[:,None])
    blocks.append(np.ones((len(query),1)))
    result = np.column_stack(blocks)
    penalty = np.diag(np.r_[np.ones(regularized),np.zeros(result.shape[1]-regularized)])
    return result,penalty


def fit_grid(train,target,validation,labels,penalty):
    trace, best, best_loss = [], None, float("inf")
    fit_seconds,validation_seconds = 0.,0.
    for lam in control.LAMBDAS:
        start = time.perf_counter()
        matrix = np.vstack([train,np.sqrt(lam)*penalty])
        rhs = np.r_[target,np.zeros(train.shape[1])]
        weights,_,rank,singular = np.linalg.lstsq(matrix,rhs,rcond=None)
        residual = train.T@(train@weights-target)+lam*penalty@weights
        fit_seconds += time.perf_counter()-start
        start = time.perf_counter()
        loss = float(np.mean((validation@weights-labels)**2))
        validation_seconds += time.perf_counter()-start
        trace.append({"lambda":lam,"validation_mse":loss,"rank":int(rank),
                      "singular_values":singular.tolist(),
                      "normal_residual_inf":float(np.max(abs(residual)))})
        if loss < best_loss:
            best,best_loss,selected = weights.copy(),loss,lam
    return best,{"lambda":selected,"validation_mse":best_loss,"trace":trace,
                 "fit_seconds":fit_seconds,"validation_seconds":validation_seconds}


def fit(primary,output):
    started = time.perf_counter()
    summary,source = control.primary_evidence(primary)
    output.mkdir(parents=True,exist_ok=False)
    pins = dict(source["sha256"])
    for path in (HERE/"run_query.py",HERE/"PROTOCOL.md",CONTROL):
        pins[str(path.relative_to(ROOT))] = digest(path)
    write(output/"SOURCE_SEAL.json",{"sha256":pins,
          "primary_summary_sha256":digest(primary/"SUMMARY.json")})
    records,costs = [],[]
    for seed in SEEDS:
        data = np.load(primary/f"data_{seed}.npz",allow_pickle=False)
        x,y,xv,yv = (data[k] for k in ("train_x","train_y","validation_x","validation_y"))
        q,qv = x[:,30,4],xv[:,30,4]
        for arm in ARMS:
            start = time.perf_counter()
            archive = np.load(primary/f"{seed}_{arm}.npz",allow_pickle=False)
            params = control.parameters(archive,"initial_")
            model = Network(arm)
            f = checked(model.forward(params,x),arm)["features"]
            fv = checked(model.forward(params,xv),arm)["features"]
            costs.append({"seed":seed,"arm":arm,"feature_setup_seconds":time.perf_counter()-start})
            for method in METHODS:
                train,penalty = design(f,q,method)
                validation,_ = design(fv,qv,method)
                weights,selection = fit_grid(train,y,validation,yv,penalty)
                name = f"{seed}_{arm}_{method}.npz"
                np.savez_compressed(output/name,weights=weights,
                                    **{f"hidden_{k}":v for k,v in params.items()})
                records.append({"seed":seed,"arm":arm,"method":method,
                                "fitted_scalars":len(weights),"artifact":name,
                                "artifact_sha256":digest(output/name),"selection":selection})
        print(json.dumps({"fit_seed":seed,"query_candidates":6}),flush=True)
    write(output/"FIT.json",{"records":records,"feature_costs":costs,
          "wall_seconds_after_imports":time.perf_counter()-started,
          "test_arrays_accessed":False,"post_primary_architecture_diagnostic":True})
    write(output/"CANDIDATES_SEAL.json",{"fit_sha256":digest(output/"FIT.json"),
          "source_seal_sha256":digest(output/"SOURCE_SEAL.json"),
          "data_sha256":summary["data_sha256"],
          "artifacts":{r["artifact"]:r["artifact_sha256"] for r in records}})


def evaluate(primary,output):
    started = time.perf_counter()
    summary,_ = control.primary_evidence(primary)
    seal,source = read(output/"CANDIDATES_SEAL.json"),read(output/"SOURCE_SEAL.json")
    if digest(output/"FIT.json") != seal["fit_sha256"] or digest(output/"SOURCE_SEAL.json") != seal["source_seal_sha256"]:
        raise ValueError("query fit seal mismatch")
    if summary["data_sha256"] != seal["data_sha256"] or digest(primary/"SUMMARY.json") != source["primary_summary_sha256"]:
        raise ValueError("primary identity changed")
    for name,sha in source["sha256"].items():
        if digest(ROOT/name) != sha:
            raise ValueError("query diagnostic source changed: "+name)
    for name,sha in seal["artifacts"].items():
        if digest(output/name) != sha:
            raise ValueError("query candidate changed: "+name)
    write(output/"TEST_ACCESS_STARTED.json",{"candidates_seal_sha256":digest(output/"CANDIDATES_SEAL.json")})
    records,costs = [],[]
    fit_report = read(output/"FIT.json")
    for seed in SEEDS:
        data = np.load(primary/f"data_{seed}.npz",allow_pickle=False)
        xt,yt = data["test_x"],data["test_y"]
        query = xt[:,30,4]
        for arm in ARMS:
            items = [r for r in fit_report["records"] if r["seed"]==seed and r["arm"]==arm]
            archive = np.load(output/items[0]["artifact"],allow_pickle=False)
            params = control.parameters(archive,"hidden_")
            start = time.perf_counter()
            run = checked(Network(arm).forward(params,xt),arm)
            features = run["features"]
            costs.append({"seed":seed,"arm":arm,"test_feature_setup_seconds":time.perf_counter()-start,
                          "mass_error":run["mass_error"],"minimum_state":run["minimum_state"]})
            for item in items:
                archive = np.load(output/item["artifact"],allow_pickle=False)
                for key in control.KEYS:
                    if not np.array_equal(archive["hidden_"+key],params[key]):
                        raise ValueError("heads do not share the same frozen encoder")
                start = time.perf_counter()
                matrix,_ = design(features,query,item["method"])
                prediction = matrix@archive["weights"]
                mse = float(np.mean((prediction-yt)**2))
                seconds = time.perf_counter()-start
                name = item["artifact"].replace(".npz","_prediction.npz")
                np.savez_compressed(output/name,prediction=prediction)
                row = {"seed":seed,"arm":arm,"method":item["method"],"test_mse":mse,
                       "fitted_scalars":item["fitted_scalars"],"selection":item["selection"],
                       "prediction_seconds":seconds,"prediction_artifact":name,"prediction_sha256":digest(output/name)}
                records.append(row)
                print(json.dumps({k:row[k] for k in ("seed","arm","method","test_mse")}),flush=True)
    write(output/"EVALUATION.json",{"records":records,"feature_costs":costs,
          "supplementary_test_encoder_forwards":6,"supplementary_readout_evaluations":len(records),
          "test_population_previously_observed":True,"wall_seconds_after_imports":time.perf_counter()-started,
          "candidates_seal_sha256":digest(output/"CANDIDATES_SEAL.json")})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase",choices=("fit","evaluate"))
    parser.add_argument("--primary",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    (fit if args.phase=="fit" else evaluate)(args.primary.resolve(),args.output.resolve())


if __name__ == "__main__":
    main()
