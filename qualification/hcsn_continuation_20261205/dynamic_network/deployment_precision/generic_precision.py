"""Append fixed generic-head precision diagnostics on already observed data."""

import argparse
import json
from pathlib import Path
import time

import numpy as np

from run_precision import ROOT,HERE,control,digest,read,write,design
from model import Network
from backend import Network32,require32


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--generic",type=Path,default=HERE.parent/"generic_readout_controls/generic_run_completed")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    generic,output = args.generic.resolve(),args.output.resolve()
    started = time.perf_counter()
    seal,source = read(generic/"CANDIDATES_SEAL.json"),read(generic/"SOURCE_SEAL.json")
    fit,prior = read(generic/"FIT.json"),read(generic/"EVALUATION.json")
    if digest(generic/"FIT.json") != seal["fit_sha256"] or digest(generic/"SOURCE_SEAL.json") != seal["source_seal_sha256"]:
        raise ValueError("generic source/fit seal mismatch")
    for name,sha in seal["artifacts"].items():
        if digest(generic/name) != sha:
            raise ValueError("generic selected artifacts changed")
    pins = dict(source["sha256"])
    for path in (HERE/"GENERIC_PRECISION_PROTOCOL.md",HERE/"generic_precision.py",HERE/"run_precision.py",HERE/"backend.py",CONTROL):
        pins[str(path.relative_to(ROOT))] = digest(path)
    for name,sha in pins.items():
        if digest(ROOT/name) != sha:
            raise ValueError("generic precision source mismatch")
    output.mkdir(parents=True,exist_ok=False)
    write(output/"SOURCE_SEAL.json",{"sha256":pins,"generic_candidate_seal_sha256":digest(generic/"CANDIDATES_SEAL.json"),
          "previous_generic_evaluation_sha256":digest(generic/"EVALUATION.json")})
    bundle_pins = {}
    for item in fit["records"]:
        params = control.parameters(np.load(generic/item["candidate"],allow_pickle=False))
        np.savez_compressed(output/item["candidate"],**{"p64_"+k:v for k,v in params.items()},
                            **{"p32_"+k:v.astype(np.float32) for k,v in params.items()})
        bundle_pins[item["candidate"]] = digest(output/item["candidate"])
    write(output/"CANDIDATES_SEAL.json",{"artifacts":bundle_pins,"source_seal_sha256":digest(output/"SOURCE_SEAL.json"),
          "refit_count":0,"source_candidates":{r["candidate"]:r["candidate_sha256"] for r in fit["records"]}})
    write(output/"TEST_ACCESS_STARTED.json",{"candidates_seal_sha256":digest(output/"CANDIDATES_SEAL.json"),"populations_previously_observed":True})
    records,costs = [],[]
    for item in fit["records"]:
        archive = np.load(output/item["candidate"],allow_pickle=False)
        p64,p32 = control.parameters(archive,"p64_"),control.parameters(archive,"p32_")
        head64,head32 = np.r_[p64["readout"],p64["offset"]],np.r_[p32["readout"],p32["offset"]]
        for population in ("id","ood"):
            meta = next(d for d in prior["datasets"] if d["model_seed"]==item["seed"] and d["population"]==population)
            path = generic/meta["artifact"]
            if digest(path) != meta["sha256"]:
                raise ValueError("generic evaluation dataset changed")
            data = np.load(path,allow_pickle=False)
            x,target = data["x"],data["target"]
            start = time.perf_counter()
            f64 = Network(item["arm"]).forward(p64,x)
            time64 = time.perf_counter()-start
            start = time.perf_counter()
            f32 = Network32(item["arm"]).forward(p32,x.astype(np.float32))
            time32 = time.perf_counter()-start
            matrix64 = design(f64["features"],x[:,30,4],"linear")
            matrix32 = design(f32["features"],x[:,30,4].astype(np.float32),"linear")
            predictions = {"float64":matrix64@head64,"head_float32":matrix64@head32.astype(np.float64),
                           "full_float32":matrix32@head32}
            require32(features=f32["features"],head=head32,prediction=predictions["full_float32"])
            filename = f'{item["seed"]}_{item["arm"]}_{population}_predictions.npz'
            np.savez_compressed(output/filename,**predictions,float64_direct=f64["prediction"],full_float32_direct=f32["prediction"])
            direct_mse = float(np.mean((f64["prediction"]-target)**2))
            old = next(r for r in prior["records"] if r["seed"]==item["seed"] and r["arm"]==item["arm"] and r["population"]==population)
            costs.append({"seed":item["seed"],"arm":item["arm"],"population":population,
                          "float64_forward_seconds":time64,"float32_forward_seconds":time32,
                          "float32_dtype":f32["dtype"],"mass_error":f32["mass_error"],"minimum_state":f32["minimum_state"],
                          "float32_invariants_passed":bool(f32["mass_error"]<=1e-4 and f32["minimum_state"]>=-1e-7),
                          "float64_direct_mse":direct_mse,"previous_direct_mse":old["mse"],
                          "float64_direct_vs_augmented_max_difference":float(np.max(abs(f64["prediction"]-predictions["float64"]))),
                          "float32_direct_mse":float(np.mean((f32["prediction"].astype(float)-target)**2))})
            for precision,prediction in predictions.items():
                p = prediction.astype(np.float64)
                finite = bool(np.all(np.isfinite(p)))
                records.append({"seed":item["seed"],"arm":item["arm"],"population":population,"precision":precision,
                                "finite":finite,"mse":float(np.mean((p-target)**2)) if finite else None,
                                "dtype":str(prediction.dtype),"prediction_artifact":filename,"prediction_sha256":digest(output/filename),
                                "max_abs_head":item["max_abs_selected_head"],"head_l2":item["selected_head_l2"],
                                "training_design":item["selection"]["training_design"]})
            print(json.dumps({"evaluated_seed":item["seed"],"arm":item["arm"],"population":population}),flush=True)
    write(output/"EVALUATION.json",{"records":records,"costs":costs,"candidate_count":6,
          "refit_count":0,"additional_independent_populations":0,"source_datasets":prior["datasets"],
          "wall_seconds_after_imports":time.perf_counter()-started,
          "candidates_seal_sha256":digest(output/"CANDIDATES_SEAL.json")})


CONTROL = HERE.parent/"readout_controls/run.py"
if __name__ == "__main__":
    main()
