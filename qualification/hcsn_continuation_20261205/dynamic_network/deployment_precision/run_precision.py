"""Prepare fixed precision bundles, then evaluate fresh ID/OOD episodes once."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import scipy
from scipy.linalg import solve as dense_solve

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(HERE.parent))
from model import DT, Network, initialize
from experiment import SEEDS, data
from backend import Network32, require32, solve32

CONTROL = HERE.parent/"readout_controls/run.py"
spec = importlib.util.spec_from_file_location("precision_head_controls",CONTROL)
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)
digest,read,write = control.digest,control.read,control.write
FRESH = dict(zip(SEEDS,(65321,65323,65329)))


def design(features,query,mode):
    blocks = [features]
    if mode == "query_interaction":
        blocks.append(features*query[:,None])
    if mode != "linear":
        blocks.append(query[:,None])
    blocks.append(np.ones((len(query),1),dtype=features.dtype))
    result = np.column_stack(blocks)
    if result.dtype != features.dtype:
        raise TypeError("readout design promoted dtype")
    return result


def verify_prior(path):
    seal,source = read(path/"CANDIDATES_SEAL.json"),read(path/"SOURCE_SEAL.json")
    if digest(path/"FIT.json") != seal["fit_sha256"] or digest(path/"SOURCE_SEAL.json") != seal["source_seal_sha256"]:
        raise ValueError("prior control seal mismatch")
    for name,sha in source["sha256"].items():
        if digest(ROOT/name) != sha:
            raise ValueError("prior control source changed")
    for name,sha in seal["artifacts"].items():
        if digest(path/name) != sha:
            raise ValueError("prior candidate changed")
    return read(path/"FIT.json"),source


def dtype_qualification():
    x,_ = data(65199,4)
    params = initialize(65199)
    p32 = {k:v.astype(np.float32) for k,v in params.items()}
    rows = []
    for arm in ("hcsn","tanh_state_matched"):
        ref = Network(arm).forward(params,x)
        actual = Network32(arm).forward(p32,x.astype(np.float32))
        rows.append({"arm":arm,"dtype":actual["dtype"],
                     "max_feature_error":float(np.max(abs(actual["features"].astype(float)-ref["features"]))),
                     "max_output_error":float(np.max(abs(actual["prediction"].astype(float)-ref["prediction"]))),
                     "mass_error":actual["mass_error"],"minimum_state":actual["minimum_state"]})
    model = Network32("hcsn")
    up,down = model.rate32(np.linspace(-29,29,8,dtype=np.float32)[None,:])
    rhs = np.random.default_rng(65199).uniform(size=up.shape).astype(np.float32)
    actual = solve32(up,down,rhs)
    errors = []
    for j in range(8):
        diagonal = (np.float32(1)+np.float32(DT)*(up[0,j]+down[0,j])).astype(float)
        upper = (-np.float32(DT)*down[0,j,1:]).astype(float)
        lower = (-np.float32(DT)*up[0,j,:-1]).astype(float)
        matrix = np.diag(diagonal)+np.diag(upper,1)+np.diag(lower,-1)
        expected = dense_solve(matrix,rhs[0,j].astype(float))
        errors.append(float(np.max(abs(expected-actual[0,j].astype(float)))))
    passed = max(errors) < 1e-5 and all(r["mass_error"] <= 1e-4 and r["minimum_state"] >= -1e-7 for r in rows)
    return {"rows":rows,"rounded_matrix_solve_errors":errors,"passed":passed}


def prepare(primary,heads,queries,output):
    started = time.perf_counter()
    summary,primary_source = control.primary_evidence(primary)
    head_fit,head_source = verify_prior(heads)
    query_fit,query_source = verify_prior(queries)
    output.mkdir(parents=True,exist_ok=False)
    pins = dict(primary_source["sha256"])
    pins.update(head_source["sha256"])
    pins.update(query_source["sha256"])
    for path in (HERE/"backend.py",HERE/"run_precision.py",HERE/"PROTOCOL.md",HERE/"REPAIR.md"):
        pins[str(path.relative_to(ROOT))] = digest(path)
    write(output/"SOURCE_SEAL.json",{"sha256":pins,"primary_data_sha256":summary["data_sha256"],
          "prior_candidate_seals":{"heads":digest(heads/"CANDIDATES_SEAL.json"),"queries":digest(queries/"CANDIDATES_SEAL.json")},
          "environment":{"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,
                         "threads":{key:os.environ.get(key) for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")}}})
    qualification = dtype_qualification()
    write(output/"QUALIFICATION.json",qualification)
    if not qualification["passed"]:
        raise ArithmeticError("FP32 numerical qualification failed")
    records = []
    for origin,folder,fit_report in (("head",heads,head_fit),("query",queries,query_fit)):
        for item in fit_report["records"]:
            archive = np.load(folder/item["artifact"],allow_pickle=False)
            if origin == "head":
                params = control.parameters(archive)
                weights = np.r_[params["readout"],params["offset"]]
                arm,mode = "hcsn","linear"
            else:
                params = control.parameters(archive,"hidden_")
                weights,arm,mode = archive["weights"],item["arm"],item["method"]
            hidden_sha = hashlib.sha256(b"".join(params[k].tobytes() for k in control.HIDDEN)).hexdigest()
            ident = f'{item["seed"]}_{origin}_{arm}_{item["method"]}'
            name = ident+".npz"
            np.savez_compressed(output/name,head64=weights,head32=weights.astype(np.float32),
                                **{"p64_"+k:v for k,v in params.items()},
                                **{"p32_"+k:v.astype(np.float32) for k,v in params.items()})
            records.append({"id":ident,"seed":item["seed"],"arm":arm,"mode":mode,
                            "origin":origin,"method":item["method"],"group":f'{item["seed"]}_{arm}_{hidden_sha}',
                            "artifact":name,"artifact_sha256":digest(output/name),
                            "source_candidate_sha256":digest(folder/item["artifact"]),
                            "head_max_abs":float(np.max(abs(weights))),"head_l2":float(np.linalg.norm(weights))})
    spectral,feature_costs = [],[]
    for group in sorted({r["group"] for r in records}):
        members = [r for r in records if r["group"]==group]
        item = members[0]
        archive = np.load(output/item["artifact"],allow_pickle=False)
        params = control.parameters(archive,"p64_")
        original_data = np.load(primary/f'data_{item["seed"]}.npz',allow_pickle=False)
        x = original_data["train_x"]
        start = time.perf_counter()
        features = Network(item["arm"]).forward(params,x)["features"]
        feature_costs.append({"group":group,"training_feature_seconds":time.perf_counter()-start})
        for member in members:
            matrix = design(features,x[:,30,4],member["mode"])
            singular = np.linalg.svd(matrix,compute_uv=False)
            cutoff = singular[0]*max(matrix.shape)*np.finfo(float).eps
            spectral.append({"id":member["id"],"training_design_shape":list(matrix.shape),
                             "singular_values":singular.tolist(),"effective_rank":int(np.sum(singular>cutoff)),
                             "rank_cutoff":float(cutoff),"condition":float(singular[0]/singular[-1]) if singular[-1]>0 else None})
    write(output/"PREPARATION.json",{"records":records,"spectral_diagnostics":spectral,
          "feature_costs":feature_costs,"fresh_data_generated":False,"fresh_seed_mapping":FRESH,
          "wall_seconds_after_imports":time.perf_counter()-started})
    write(output/"CANDIDATES_SEAL.json",{"preparation_sha256":digest(output/"PREPARATION.json"),
          "source_seal_sha256":digest(output/"SOURCE_SEAL.json"),"qualification_sha256":digest(output/"QUALIFICATION.json"),
          "artifacts":{r["artifact"]:r["artifact_sha256"] for r in records}})
    print(json.dumps({"prepared_candidates":len(records),"FP32_qualification":qualification["passed"]}),flush=True)


def evaluate(output):
    started = time.perf_counter()
    seal,source = read(output/"CANDIDATES_SEAL.json"),read(output/"SOURCE_SEAL.json")
    for file,key in (("PREPARATION.json","preparation_sha256"),("SOURCE_SEAL.json","source_seal_sha256"),("QUALIFICATION.json","qualification_sha256")):
        if digest(output/file) != seal[key]:
            raise ValueError("precision seal mismatch")
    for name,sha in source["sha256"].items():
        if digest(ROOT/name) != sha:
            raise ValueError("precision source changed")
    for name,sha in seal["artifacts"].items():
        if digest(output/name) != sha:
            raise ValueError("precision candidate changed")
    write(output/"FRESH_DATA_ACCESS_STARTED.json",{"candidates_seal_sha256":digest(output/"CANDIDATES_SEAL.json")})
    preparation = read(output/"PREPARATION.json")
    candidates,records,costs,data_pins = preparation["records"],[],[],{}
    for seed in SEEDS:
        for scope,offset,multiplier in (("ID",0,1.),("OOD",10000,1.5)):
            x,target = data(FRESH[seed]+offset,1024)
            x[:,:,0] *= multiplier
            x[:,:,2] *= multiplier
            target *= multiplier
            name = f"fresh_{seed}_{scope}.npz"
            np.savez_compressed(output/name,x=x,target=target)
            data_pins[name] = {"sha256":digest(output/name),"rng_seed":FRESH[seed]+offset,"message_range":[-multiplier,multiplier],"episodes":len(target),
                              "arrays":{label:{"dtype":str(array.dtype),"shape":list(array.shape),"raw_sha256":hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()}
                                        for label,array in (("x",x),("target",target))}}
            selected = [r for r in candidates if r["seed"]==seed]
            for group in sorted({r["group"] for r in selected}):
                members = [r for r in selected if r["group"]==group]
                item = members[0]
                bundle = np.load(output/item["artifact"],allow_pickle=False)
                p64,p32 = control.parameters(bundle,"p64_"),control.parameters(bundle,"p32_")
                start = time.perf_counter()
                f64 = Network(item["arm"]).forward(p64,x)
                time64 = time.perf_counter()-start
                start = time.perf_counter()
                f32 = Network32(item["arm"]).forward(p32,x.astype(np.float32))
                time32 = time.perf_counter()-start
                costs.append({"group":group,"scope":scope,"float64_feature_seconds":time64,"float32_feature_seconds":time32,
                              "float64_mass_error":f64["mass_error"],"float32_mass_error":f32["mass_error"],
                              "float32_minimum_state":f32["minimum_state"],"float32_dtype":f32["dtype"],
                              "float32_invariants_passed":bool(f32["mass_error"]<=1e-4 and f32["minimum_state"]>=-1e-7)})
                for member in members:
                    archive = np.load(output/member["artifact"],allow_pickle=False)
                    for key in control.HIDDEN:
                        if not np.array_equal(archive["p64_"+key],p64[key]):
                            raise ValueError("shared-feature hidden identity mismatch")
                    start = time.perf_counter()
                    matrix64 = design(f64["features"],x[:,30,4],member["mode"])
                    matrix32 = design(f32["features"],x[:,30,4].astype(np.float32),member["mode"])
                    predictions = {"float64":matrix64@archive["head64"],
                                   "head_float32":matrix64@archive["head32"].astype(np.float64),
                                   "full_float32":matrix32@archive["head32"]}
                    require32(design=matrix32,head=archive["head32"],prediction=predictions["full_float32"])
                    arithmetic_seconds = time.perf_counter()-start
                    pred_name = f'{member["id"]}_{scope}_predictions.npz'
                    np.savez_compressed(output/pred_name,**predictions)
                    for precision,prediction in predictions.items():
                        p = prediction.astype(np.float64)
                        finite = bool(np.all(np.isfinite(p)))
                        difference = p-predictions["float64"]
                        records.append({"id":member["id"],"seed":seed,"arm":member["arm"],"origin":member["origin"],
                                        "method":member["method"],"scope":scope,"precision":precision,"prediction_dtype":str(prediction.dtype),
                                        "finite":finite,"mse":float(np.mean((p-target)**2)) if finite else None,
                                        "max_abs_difference_from_float64":float(np.max(abs(difference))) if finite else None,
                                        "prediction_artifact":pred_name,"prediction_sha256":digest(output/pred_name),
                                        "all_three_readout_seconds":arithmetic_seconds})
            print(json.dumps({"evaluated_model_seed":seed,"scope":scope,"fixed_heads":len(selected)}),flush=True)
    write(output/"EVALUATION.json",{"records":records,"shared_encoder_costs":costs,"data":data_pins,
          "candidate_count":len(candidates),"precision_conditions":3,"fresh_populations":6,
          "wall_seconds_after_imports":time.perf_counter()-started,
          "candidates_seal_sha256":digest(output/"CANDIDATES_SEAL.json"),"tuning_after_fresh_data":False})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase",choices=("prepare","evaluate"))
    parser.add_argument("--primary",type=Path,default=HERE.parent/"task_run")
    parser.add_argument("--heads",type=Path,default=HERE.parent/"readout_controls/control_run")
    parser.add_argument("--queries",type=Path,default=HERE.parent/"query_interaction/query_run")
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    if args.phase=="prepare":
        prepare(args.primary.resolve(),args.heads.resolve(),args.queries.resolve(),args.output.resolve())
    else:
        evaluate(args.output.resolve())


if __name__ == "__main__":
    main()
