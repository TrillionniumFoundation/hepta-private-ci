"""Training-trajectory amplitude-control experiment as preregistered in PROTOCOL.md."""
import time
START=time.perf_counter()

import argparse
import hashlib
import inspect
import json
import os
from pathlib import Path

for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"
import numpy as np
import torch
import study
import matched_network as mn


ARMS=("credit_loss","raw_put","matched_put","matched_permuted")
SEEDS=(71,137,263)
SOURCES={"study":"e3e09d612562cabdfa08a893d34d3479b1c1e736864a9401dc139ebeb3b8519a",
         "original":"da2a5ae3e2160c901820017323c65da868b54fa5a540ae15637442a6a8099d2b",
         "pricing":"fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35",
         "fv":"5acfeb8f89a79f9ce5e6cf75d3144c0c6e9d77db02ff3a51726d50fdc2ee9497",
         "protocol":"7771cdfcf38fbb4cd4566889584c3538cd9d6f3880f73b0ffd4bf4aab35b4fff"}


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parameter_signature(model):
    return {k:hashlib.sha256(v.detach().cpu().contiguous().numpy().tobytes()).hexdigest()
            for k,v in model.named_parameters()}


@torch.no_grad()
def collect_moments(credit,training):
    grams=torch.zeros(2,2,4,4,dtype=torch.float64)
    support=torch.zeros(2,2,dtype=torch.float64)
    masses=torch.zeros(2,dtype=torch.float64)
    n=0
    for batch in training.split(48):
        states = [cell.initial_state(len(batch)) for cell in credit.cells]
        for frame in batch.transpose(0,1):
            wire=frame
            for layer,cell in enumerate(credit.cells):
                state=cell.step(wire,states[layer])
                states[layer]=state
                wire=state.log_boundary
                u=mn.principal_weight(wire,cell.log_wall_gain).reshape(-1)
                active=state.active.double().reshape(-1,4)
                masses[layer]+=active.sum()
                for e,weight in enumerate((1-u,u)):
                    grams[layer,e]+=(active*weight[:,None]).T @ active
                    support[layer,e]+=weight.sum()
            n+=len(batch)*6
    if not torch.all(support>0):
        raise ValueError("unoccupied reference principal endpoint")
    return grams/support[:,:,None,None],{"responsibility_sums":support.tolist(),
            "mean_active_mass_by_layer":(masses/n).tolist(),"unit_time_observations_per_layer":n}


def fit(arm,model,x,y,ids,out):
    trace=[]
    t=time.perf_counter()
    study.train_network(model,True,x,y,ids,trace)
    duration=time.perf_counter()-t
    t=time.perf_counter()
    weight=study.save_weights(model,arm,out)
    return {"weights_sha256":weight,"fit_seconds":duration,"seal_seconds":time.perf_counter()-t,"trace":trace}


@torch.no_grad()
def final_scores(model,x):
    z,risk=[],[]
    for batch in x.split(48):
        logits,state=model(batch.transpose(0,1).contiguous())
        z.append(logits[-1])
        risk.append(state[-1].credit_loss)
    return torch.cat(z,0),torch.cat(risk,0)


@torch.no_grad()
def reference_checks(model):
    rows=[]
    for cell in model.cells:
        u=torch.linspace(0,1,101,dtype=torch.float64)
        c2,q2,gain=cell.moments_and_scale(u)
        err=torch.max(torch.abs(gain**2*q2/c2-1)).item()
        finite=torch.isfinite(gain).all().item()
        if not finite or c2.min()<=0 or q2.min()<=0 or err>5e-12:
            raise ValueError("invalid amplitude matching")
        rows.append({"min_credit_second_moment":c2.min().item(),"min_candidate_second_moment":q2.min().item(),
                     "min_gain":gain.min().item(),"max_gain":gain.max().item(),"max_relative_error":err})
    return rows


def run(args):
    out=args.output
    out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    sources={k:file_hash(inspect.getfile(module)) for k,module in
             {"study":study,"original":study.original,"pricing":study.pricing,"fv":study.torch_fv,"matched_network":mn}.items()}
    sources["protocol"]=file_hash(Path(__file__).with_name("PROTOCOL.md"))
    sources["runner"]=file_hash(Path(__file__))
    assert all(sources[k]==v for k,v in SOURCES.items())
    x,y,held,target,data=study.read_inputs(args.data_dir)
    assert data["archive_sha256"]=="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d"
    ids=np.random.default_rng(args.seed+10000).integers(0,6600,(48,24),dtype=np.int64)
    np.save(out/"training_ids.npy",ids)
    ids=torch.from_numpy(ids)
    credit=study.make_model("finite_volume",args.seed)
    initial={k:p.detach().clone() for k,p in credit.named_parameters()}
    start_signature=parameter_signature(credit)
    records={"credit_loss":fit("credit_loss",credit,x,y,ids,out)}
    tic=time.perf_counter()
    moments,calibration=collect_moments(credit,x[ids.flatten()])
    np.save(out/"calibration_moments.npy",moments.numpy())
    capture_seconds=time.perf_counter()-tic
    calibration.update(source_credit_checkpoint=records["credit_loss"]["weights_sha256"],
                       capture_seconds=capture_seconds,matrix_sha256=file_hash(out/"calibration_moments.npy"))
    models={"credit_loss":credit}
    for arm in ARMS[1:]:
        tic=time.perf_counter()
        torch.manual_seed(args.seed)
        model=mn.MatchedNetwork(arm,moments)
        with torch.no_grad():
            assert set(dict(model.named_parameters()))==set(initial)
            for k,p in model.named_parameters():
                p.copy_(initial[k])
        assert parameter_signature(model)==start_signature
        checks=reference_checks(model) if arm.startswith("matched") else None
        construct_seconds=time.perf_counter()-tic
        records[arm]=fit(arm,model,x,y,ids,out)
        records[arm].update(reference_checks=checks,construct_and_check_seconds=construct_seconds)
        models[arm]=model
    study.save_json(out/"pre_held_seal.json",records)
    all_hits={}
    for arm,model in models.items():
        row=records[arm]
        t=time.perf_counter()
        _,train_risk=final_scores(model,x[ids.flatten()])
        row["train_final_risk_rms"]=train_risk.double().square().mean().sqrt().item()
        row["training_rms_seconds"]=time.perf_counter()-t
        t=time.perf_counter()
        logits,risk=final_scores(model,held)
        row.update(study.scores(logits,target,arm,out))
        row["held_final_risk_rms"]=risk.double().square().mean().sqrt().item()
        np.save(out/(arm+"_held_risk.npy"),risk.numpy())
        row["held_risk_sha256"]=file_hash(out/(arm+"_held_risk.npy"))
        all_hits[arm]=logits.argmax(1)==target
        row["held_seconds"]=time.perf_counter()-t
        own=row["fit_seconds"]+row["seal_seconds"]+row["training_rms_seconds"]+row["held_seconds"]+row.get("construct_and_check_seconds",0)
        row["charged_with_auxiliary_fit_capture_and_corpus"]=data["corpus_seconds"]+own+capture_seconds
        if arm!="credit_loss":
            row["charged_with_auxiliary_fit_capture_and_corpus"]+=records["credit_loss"]["fit_seconds"]+records["credit_loss"]["seal_seconds"]
    pairs={}
    for comp in ("matched_permuted","credit_loss","raw_put"):
        h0,h1=all_hits["matched_put"],all_hits[comp]
        d=h0.int()-h1.int()
        pairs[comp]={"correct_difference":int(d.sum()),"matched_only":int((d>0).sum()),
                     "comparator_only":int((d<0).sum()),"nll_delta":records["matched_put"]["nll"]-records[comp]["nll"]}
    check=lambda against: pairs[against]['correct_difference']>0 and pairs[against]['nll_delta']<=0
    report={"seed":args.seed,"arms":records,"paired_matched_minus":pairs,"shape_gate_for_seed":check("matched_permuted"),
            "strong_gate_for_seed":check("matched_permuted") and check("credit_loss"),"calibration":calibration,
            "initial_parameter_signature":start_signature,"dataset":data,"sources":sources,
            "indices_sha256":file_hash(out/"training_ids.npy"),"python_process_seconds":time.perf_counter()-START}
    study.save_json(out/"result.json",report)
    print(json.dumps({k:[r["accuracy"],r["nll"],r["held_final_risk_rms"]] for k,r in records.items()}),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",choices=SEEDS,type=int,required=True)
    parser.add_argument("--data-dir",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args())
