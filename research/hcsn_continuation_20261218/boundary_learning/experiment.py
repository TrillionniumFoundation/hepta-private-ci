"""Frozen boundary-only identification panel; each attempted fit is retained."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import scipy
from scipy.integrate import solve_ivp

from decoder import chart_bounds, invert_jet
from identify import fit_boundaries, infer_prefix_state, integral_design, solve_linear
from model import Profile
from proof import prove

HERE=Path(__file__).resolve().parent


def serial(value):
    if isinstance(value,np.ndarray):
        return value.tolist()
    if isinstance(value,np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def write_json(path,value):
    path.write_text(json.dumps(value,default=serial,indent=2,allow_nan=False)+"\n")


def integrate(profile,weights,gains,initial,phase,times,settings,start_time=0.):
    calls=0
    def rhs(t,y):
        nonlocal calls
        calls+=1
        if calls>settings["max_rhs_calls"]:
            raise RuntimeError("declared RHS budget exhausted")
        return profile.rhs(t,y,weights,gains,phase)
    started=time.perf_counter()
    sol=solve_ivp(rhs,(start_time,float(times[-1])),np.asarray(initial).ravel(),
        t_eval=times,method="DOP853",rtol=settings["rtol"],atol=settings["atol"],
        max_step=settings["max_step"])
    if not sol.success or not np.isfinite(sol.y).all():
        raise RuntimeError(sol.message)
    state=sol.y.T.reshape(len(times),profile.n,3)
    boundary=profile.features(state[:,:,0],state[:,:,2])["b"]
    return {"states_x_h_z":state,"boundary":boundary,"rhs_calls":calls,
            "wall_seconds":time.perf_counter()-started,"solver_message":sol.message}


def admissible(weights,gains,guard):
    return bool(np.all(gains>guard["gain_min"]) and np.all(gains<=guard["gain_max"])
        and np.all(np.sum(abs(weights),axis=1)<=guard["row_l1_max"]))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=HERE/"run_v1")
    args=parser.parse_args()
    p=json.loads((HERE/"protocol.json").read_text())
    for path,expected in p["source_sha256"].items():
        if hashlib.sha256((HERE/path).read_bytes()).hexdigest()!=expected:
            raise ValueError("frozen source mismatch: "+path)
    out=args.output
    if out.exists():
        raise FileExistsError("result directory already exists")
    out.mkdir(parents=True)
    started=time.perf_counter()
    profile=Profile(p["known_profile"])
    write_json(out/"exact_bounds.json",prove(p))
    W=np.array(p["teacher"]["weights"]); gains=np.array(p["teacher"]["gains"])
    if not admissible(W,gains,p["adoption_guard"]):
        raise ValueError("teacher outside declared graph bounds")
    dt=min(p["measurement_steps"])
    times=np.arange(round(p["duration"]/dt)+1)*dt
    train=[]
    for k,run in enumerate(p["teacher"]["training_runs"]):
        data=integrate(profile,W,gains,run["initial"],run["phase"],times,p["solver"])
        train.append(data)
        checkpoint=json.dumps(data,default=serial,allow_nan=False).encode()
        (out/f"teacher_train_{k}.json.gz").write_bytes(gzip.compress(checkpoint,mtime=0))
        print(json.dumps({"stage":"teacher_train","run":k,"rhs_calls":data["rhs_calls"]}),flush=True)
    summaries=[]; raw_measurements=[]; chosen={}
    panels=[]
    for step in p["measurement_steps"]:
        panels.append((step,0.,0))
        panels.extend((step,noise,seed) for noise in p["nonzero_noise_std"] for seed in p["noise_seeds"])
    for index,(step,noise,seed) in enumerate(panels):
        stride=round(step/dt); ts=times[::stride]
        rng=np.random.default_rng(seed)
        observations=[]
        for run,data in zip(p["teacher"]["training_runs"],train):
            boundary=data["boundary"][::stride].copy()
            if noise:
                boundary+=rng.normal(0,noise,boundary.shape)
            observations.append({"times":ts,"boundary":boundary,"phase":run["phase"]})
        raw_measurements.append(observations)
        record={"index":index,"measurement_step":step,"boundary_noise_std":noise,"noise_seed":seed}
        fit_started=time.perf_counter()
        try:
            result=fit_boundaries(profile,observations,p["chart"],p["filter"],p["fit_times"])
            record.update({k:v for k,v in result.items() if k!="decoded"})
            record["admissible_parameters"]=admissible(result["weights"],result["gains"],p["adoption_guard"])
            if result["status"]=="identified":
                record["weight_max_error"]=float(np.max(abs(result["weights"]-W)))
                record["gain_max_error"]=float(np.max(abs(result["gains"]-gains)))
                errors=[]; initial_truth=[]
                for run,d in enumerate(result["decoded"]):
                    indices=np.rint(d["times"]/dt).astype(int)
                    truth=train[run]["states_x_h_z"][indices]
                    errors.append({"margin_rmse":float(np.sqrt(np.mean((d["x"]-truth[:,:,0])**2))),
                                   "adaptation_rmse":float(np.sqrt(np.mean((d["z"]-truth[:,:,2])**2))),
                                   "minimum_D":d["minimum_observed_D"],"minimum_bz":d["minimum_observed_bz"]})
                    initial_truth.append(truth[0,:,1])
                record["decoded_errors"]=errors
                record["initial_recovery_max_error"]=float(np.max(abs(result["initial"]-np.array(initial_truth))))
            key=f"{step}:{noise}:{seed}"
            if key in p["holdout_fit_keys"]:
                chosen[key]=result
        except (ValueError,RuntimeError) as exc:
            record.update(status="rejected",reason=str(exc))
        record["fit_seconds"]=time.perf_counter()-fit_started
        summaries.append(record)
        write_json(out/f"fit_{index:02d}.json",record)
        print(json.dumps({"stage":"fit","index":index,"status":record["status"],
            "weight_error":record.get("weight_max_error"),"gain_error":record.get("gain_max_error")}),flush=True)
    # A deliberate duplicate source is not separable into two incoming weights.
    nominal=chosen.get(p["holdout_fit_keys"][0])
    null_record={"status":"not_available"}
    if nominal is not None and nominal["status"]=="identified":
        d=integral_design(profile,nominal["decoded"][0],p["teacher"]["training_runs"][0]["phase"])
        col=d["edges"][:,0,1]
        X=np.column_stack((col,col,d["gain"][:,0],d["initial"][:,0]))
        null_record=solve_linear(X,d["target"][:,0])
        null_record["exact_null_residual"]=float(np.max(abs(X@np.array([1.,-1.,0.,0.]))))
    write_json(out/"duplicate_source_control.json",null_record)
    holdouts=[]; holdout_raw=[]
    for case,run in enumerate(p["teacher"]["holdout_runs"]):
        truth=integrate(profile,W,gains,run["initial"],run["phase"],times,p["solver"])
        prefix_count=round(p["prefix_duration"]/dt)+1
        for key in p["holdout_fit_keys"]:
            fit=chosen.get(key)
            record={"case":case,"training_fit":key}
            if fit is None or fit["status"]!="identified" or not admissible(fit["weights"],fit["gains"],p["adoption_guard"]):
                record["status"]="training_fit_unusable";holdouts.append(record);continue
            noise=float(key.split(":")[1]);rng=np.random.default_rng(p["holdout_noise_seed"]+case)
            prefix=truth["boundary"][:prefix_count].copy()
            if noise:
                prefix+=rng.normal(0,noise,prefix.shape)
            obs={"times":times[:prefix_count],"boundary":prefix,"phase":run["phase"]}
            try:
                predictions={}
                for label,weight in (("fitted",fit["weights"]),("zero_edges",np.zeros_like(W))):
                    init=infer_prefix_state(profile,obs,weight,fit["gains"],p["chart"],p["filter"])
                    forecast_times=times[times>=p["prefix_duration"]]
                    pred=integrate(profile,weight,fit["gains"],init["state"],run["phase"],forecast_times,p["solver"],init["start_time"])
                    target=truth["states_x_h_z"][times>=p["prefix_duration"]]
                    error=pred["states_x_h_z"]-target
                    be=pred["boundary"]-truth["boundary"][times>=p["prefix_duration"]]
                    predictions[label]={"state_rmse":float(np.sqrt(np.mean(error**2))),
                        "boundary_rmse":float(np.sqrt(np.mean(be**2))),"rhs_calls":pred["rhs_calls"],
                        "prefix_start_time":init["start_time"],"available_until":init["data_available_until"]}
                    holdout_raw.append({"case":case,"training_fit":key,"label":label,
                        "prefix_observation":obs,"initial_inference":init,"prediction":pred})
                record.update(status="completed",predictions=predictions)
            except (ValueError,RuntimeError) as exc:
                record.update(status="rejected",reason=str(exc))
            holdouts.append(record)
            write_json(out/f"holdout_{case}_{len(holdouts):02d}.json",record)
        holdout_raw.append({"case":case,"truth":truth})
    extrema={"margin_min":float(min(d["states_x_h_z"][:,:,0].min() for d in train)),
             "margin_max":float(max(d["states_x_h_z"][:,:,0].max() for d in train)),
             "adaptation_min":float(min(d["states_x_h_z"][:,:,2].min() for d in train)),
             "adaptation_max":float(max(d["states_x_h_z"][:,:,2].max() for d in train))}
    raw={"times":times,"training":train,"fit_observations":raw_measurements,"holdout":holdout_raw}
    encoded=json.dumps(raw,default=serial,allow_nan=False).encode()
    (out/"raw_data.json.gz").write_bytes(gzip.compress(encoded,mtime=0))
    after={path:hashlib.sha256((HERE/path).read_bytes()).hexdigest() for path in p["source_sha256"]}
    result={"schema":"hcsn-boundary-only-learning-v1","protocol_sha256":hashlib.sha256((HERE/"protocol.json").read_bytes()).hexdigest(),
        "source_sha256_before":p["source_sha256"],"source_sha256_after":after,
        "sources_unchanged":after==p["source_sha256"],"versions":{"numpy":np.__version__,"scipy":scipy.__version__},
        "fits":summaries,"holdouts":holdouts,"duplicate_source_control":null_record,
        "teacher_training_extrema":extrema,"raw_uncompressed_sha256":hashlib.sha256(encoded).hexdigest(),
        "raw_compressed_bytes":(out/"raw_data.json.gz").stat().st_size,
        "training_rhs_calls":sum(d["rhs_calls"] for d in train),"wall_seconds":time.perf_counter()-started}
    nominal_record=next((r for r in summaries if r["measurement_step"]==min(p["measurement_steps"]) and r["boundary_noise_std"]==0),{})
    result["nominal_acceptance"]={name:nominal_record.get(name,float("inf"))<=limit
        for name,limit in p["nominal_error_targets"].items()}
    result["nominal_acceptance"]["all_nominal_parameters_admissible"]=bool(nominal_record.get("admissible_parameters",False))
    result["nominal_acceptance"]["duplicate_source_rejected"]=null_record["status"]=="rank_deficient"
    write_json(out/"summary.json",result)
    print(json.dumps({"stage":"complete","output":str(out),"seconds":result["wall_seconds"],"holdouts":holdouts},default=serial),flush=True)


if __name__=="__main__":
    main()
