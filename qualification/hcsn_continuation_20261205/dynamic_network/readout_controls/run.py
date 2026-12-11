"""Separate fit/seal and one-shot evaluation for post-primary head controls."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
from model import Network, initialize
from experiment import ARMS, SEEDS, checked, ridge as primary_ridge

KEYS = ("input", "bias", "recurrent", "readout", "offset")
HIDDEN = KEYS[:3]
LAMBDAS = (0., 1e-5, 1e-3, .01, 1.)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False)+"\n")


def primary_evidence(primary):
    summary = read(primary/"SUMMARY.json")
    identities = {(r["seed"], r["arm"]) for r in summary["records"]}
    if len(summary["records"]) != 15 or identities != {(s,a) for s in SEEDS for a in ARMS}:
        raise ValueError("all 15 primary arms must finish before controls")
    source = read(primary/"SOURCE_SEAL.json")
    for name, sha in source["sha256"].items():
        if digest(ROOT/name) != sha:
            raise ValueError("primary source changed: "+name)
    for name, sha in summary["data_sha256"].items():
        if digest(primary/name) != sha:
            raise ValueError("primary data changed: "+name)
    for record in summary["records"]:
        name = f'{record["seed"]}_{record["arm"]}.npz'
        if digest(primary/name) != record["artifact_sha256"]:
            raise ValueError("primary candidate changed: "+name)
    return summary, source


def parameters(archive, prefix=""):
    result = {key: archive[prefix+key].copy() for key in KEYS}
    if any(not np.all(np.isfinite(v)) for v in result.values()):
        raise ValueError("nonfinite parameters")
    return result


def head(params, weights):
    result = {key:value.copy() for key,value in params.items()}
    result["readout"], result["offset"] = weights[:-1].copy(), weights[-1:].copy()
    return result


def head_loss(features, target, weights):
    prediction = features@weights[:-1]+weights[-1]
    residual = prediction-target
    return .5*float(residual@residual)/len(target)


def ridge_grid(features, target, validation, labels):
    design = np.column_stack([features, np.ones(len(target))])
    rows, best, best_loss = [], None, float("inf")
    fit_seconds, validation_seconds = 0., 0.
    penalty = np.diag(np.r_[np.ones(features.shape[1]), 0.])
    for lam in LAMBDAS:
        start = time.perf_counter()
        augmented = np.vstack([design, np.sqrt(lam)*penalty])
        values = np.r_[target, np.zeros(design.shape[1])]
        weights, _, rank, singular = np.linalg.lstsq(augmented, values, rcond=None)
        normal = design.T@(design@weights-target)+lam*penalty@weights
        train_loss = head_loss(features,target,weights)
        fit_seconds += time.perf_counter()-start
        start = time.perf_counter()
        val = head_loss(validation,labels,weights)
        validation_seconds += time.perf_counter()-start
        rows.append({"lambda":lam,"training_half_mse":train_loss,"validation_half_mse":val,
                     "augmented_rank":int(rank),"augmented_singular_values":singular.tolist(),
                     "normal_residual_inf":float(np.max(abs(normal)))})
        if val < best_loss:
            best, best_loss, selected = weights.copy(), val, lam
    return best, {"lambda":selected,"validation_half_mse":best_loss,"grid":rows,
                  "fit_seconds":fit_seconds,"validation_seconds":validation_seconds}


def head_adam(features, target, validation, labels):
    start = time.perf_counter()
    weights, residual = primary_ridge(features,target)
    ridge_seconds = time.perf_counter()-start
    start = time.perf_counter()
    best_loss = head_loss(validation,labels,weights)
    validation_seconds = time.perf_counter()-start
    best, best_epoch = weights.copy(), 0
    trace = [{"epoch":0,"validation_half_mse":best_loss}]
    first, second = np.zeros_like(weights), np.zeros_like(weights)
    training_seconds = 0.
    for epoch in range(1,81):
        start = time.perf_counter()
        error = features@weights[:-1]+weights[-1]-target
        gradient = np.r_[features.T@error/len(target), error.mean()]
        norm = float(np.linalg.norm(gradient))
        gradient /= max(1.,norm)
        first = .9*first+.1*gradient
        second = .999*second+.001*gradient*gradient
        weights -= .02*(first/(1-.9**epoch))/(np.sqrt(second/(1-.999**epoch))+1e-8)
        training_seconds += time.perf_counter()-start
        if epoch % 10 == 0:
            start = time.perf_counter()
            val = head_loss(validation,labels,weights)
            validation_seconds += time.perf_counter()-start
            trace.append({"epoch":epoch,"validation_half_mse":val,"gradient_norm":norm})
            if val < best_loss:
                best, best_loss, best_epoch = weights.copy(), val, epoch
    return best, {"best_epoch":best_epoch,"validation_half_mse":best_loss,"trace":trace,
                  "ridge_seconds":ridge_seconds,"normal_residual_inf":residual,
                  "training_seconds":training_seconds,"validation_seconds":validation_seconds}


def fit(primary, output):
    start = time.perf_counter()
    summary, source = primary_evidence(primary)
    output.mkdir(parents=True,exist_ok=False)
    pins = dict(source["sha256"])
    pins.update({str((HERE/name).relative_to(ROOT)):digest(HERE/name)
                 for name in ("run.py","PROTOCOL.md")})
    write(output/"SOURCE_SEAL.json",{"sha256":pins,"primary_summary_sha256":digest(primary/"SUMMARY.json"),
          "primary_source_seal_sha256":digest(primary/"SOURCE_SEAL.json"),
          "python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__})
    records, seed_costs = [], []
    for seed in SEEDS:
        seed_start = time.perf_counter()
        data = np.load(primary/f"data_{seed}.npz",allow_pickle=False)
        # Test arrays are not accessed in this phase.
        x,y,xv,yv = (data[k] for k in ("train_x","train_y","validation_x","validation_y"))
        archive = np.load(primary/f"{seed}_hcsn.npz",allow_pickle=False)
        initial, selected = parameters(archive,"initial_"), parameters(archive,"selected_")
        if not all(np.array_equal(initial[k],initialize(seed)[k]) for k in KEYS):
            raise ValueError("initialization does not match pinned source")
        model, features, feature_cost = Network("hcsn"), {}, {}
        for label, params in (("frozen",initial),("trained",selected)):
            t = time.perf_counter()
            ft = checked(model.forward(params,x),"hcsn")["features"]
            fv = checked(model.forward(params,xv),"hcsn")["features"]
            features[label] = (ft,fv)
            feature_cost[label] = time.perf_counter()-t
        frozen_archive = np.load(primary/f"{seed}_hcsn_frozen.npz",allow_pickle=False)
        original_frozen = parameters(frozen_archive,"selected_")
        starting_head,_ = primary_ridge(features["frozen"][0],y)
        head_difference = float(np.max(abs(starting_head-np.r_[original_frozen["readout"],original_frozen["offset"]])))
        if head_difference > 1e-10:
            raise ValueError("cached features do not reproduce primary frozen ridge")
        if not all(np.array_equal(initial[k],original_frozen[k]) for k in HIDDEN):
            raise ValueError("frozen hidden parameters changed")
        candidate_specs = []
        ft,fv = features["frozen"]
        weights, receipt = head_adam(ft,y,fv,yv)
        candidate_specs.append(("frozen_head_adam",initial,weights,receipt))
        for label,params in (("frozen",initial),("trained",selected)):
            ft,fv = features[label]
            weights,receipt = ridge_grid(ft,y,fv,yv)
            method = "frozen_ridge_selected" if label == "frozen" else "trained_hidden_ridge_selected"
            candidate_specs.append((method,params,weights,receipt))
        for method,params,weights,receipt in candidate_specs:
            candidate = head(params,weights)
            if not all(np.array_equal(candidate[k],params[k]) for k in HIDDEN):
                raise AssertionError("head construction changed hidden arrays")
            filename = f"{seed}_{method}.npz"
            np.savez_compressed(output/filename,**candidate)
            records.append({"seed":seed,"method":method,"artifact":filename,
                            "artifact_sha256":digest(output/filename),"selection":receipt,
                            "hidden_source":"primary_selected" if method.startswith("trained") else "primary_initial"})
        seed_costs.append({"seed":seed,"feature_seconds":feature_cost,
                           "primary_frozen_head_max_difference":head_difference,
                           "whole_seed_seconds":time.perf_counter()-seed_start})
        print(json.dumps({"fit_seed":seed,"candidates_sealed_in_memory":len(candidate_specs)}),flush=True)
    write(output/"FIT.json",{"records":records,"seed_costs":seed_costs,
          "wall_seconds_after_imports":time.perf_counter()-start,
          "test_arrays_accessed":False,"post_primary_followup":True})
    write(output/"CANDIDATES_SEAL.json",{"fit_sha256":digest(output/"FIT.json"),
          "source_seal_sha256":digest(output/"SOURCE_SEAL.json"),
          "artifacts":{r["artifact"]:r["artifact_sha256"] for r in records},
          "data_sha256":summary["data_sha256"]})


def evaluate(primary, output):
    start = time.perf_counter()
    summary,_ = primary_evidence(primary)
    seal, source = read(output/"CANDIDATES_SEAL.json"), read(output/"SOURCE_SEAL.json")
    if digest(output/"FIT.json") != seal["fit_sha256"] or digest(output/"SOURCE_SEAL.json") != seal["source_seal_sha256"]:
        raise ValueError("control fit/source seal mismatch")
    if digest(primary/"SUMMARY.json") != source["primary_summary_sha256"]:
        raise ValueError("primary summary changed")
    for name,sha in source["sha256"].items():
        if digest(ROOT/name) != sha:
            raise ValueError("control source changed: "+name)
    if seal["data_sha256"] != summary["data_sha256"]:
        raise ValueError("test data provenance changed")
    for name,sha in seal["artifacts"].items():
        if digest(output/name) != sha:
            raise ValueError("candidate changed: "+name)
    # Exclusive marker precedes any new access to test arrays or inference.
    write(output/"TEST_ACCESS_STARTED.json",{"candidates_seal_sha256":digest(output/"CANDIDATES_SEAL.json")})
    records, cached = [], []
    fit_report = read(output/"FIT.json")
    for seed in SEEDS:
        data = np.load(primary/f"data_{seed}.npz",allow_pickle=False)
        xt,yt = data["test_x"],data["test_y"]
        model = Network("hcsn")
        for item in (r for r in fit_report["records"] if r["seed"] == seed):
            params = parameters(np.load(output/item["artifact"],allow_pickle=False))
            t = time.perf_counter()
            result = checked(model.forward(params,xt,yt),"hcsn")
            forward_seconds = time.perf_counter()-t
            predictions = f'{seed}_{item["method"]}_predictions.npz'
            np.savez_compressed(output/predictions,prediction=result["prediction"],
                                first_four_final_states=result["final_state"][:4])
            record = {"seed":seed,"method":item["method"],"test_mse":2*result["loss"],
                      "selection":item["selection"],"forward_seconds":forward_seconds,
                      "mass_error":result["mass_error"],"minimum_state":result["minimum_state"],
                      "prediction_artifact":predictions,"prediction_sha256":digest(output/predictions)}
            records.append(record)
            print(json.dumps({k:record[k] for k in ("seed","method","test_mse")}),flush=True)
        for arm in ("hcsn_frozen","hcsn"):
            archive = np.load(primary/f"{seed}_{arm}.npz",allow_pickle=False)
            mse = float(np.mean((archive["test_prediction"]-yt)**2))
            old = next(r for r in summary["records"] if r["seed"]==seed and r["arm"]==arm)
            if abs(mse-old["test_mse"]) > 1e-12:
                raise ValueError("cached primary prediction/metric mismatch")
            cached.append({"seed":seed,"arm":arm,"test_mse":mse,"kind":"prior_cached_prediction"})
    write(output/"EVALUATION.json",{"records":records,"primary_cached_comparators":cached,
          "supplementary_model_test_forwards":len(records),"test_population_previously_observed":True,
          "wall_seconds_after_imports":time.perf_counter()-start,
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
