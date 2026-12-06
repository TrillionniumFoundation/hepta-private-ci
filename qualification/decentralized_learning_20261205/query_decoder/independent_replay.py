"""Independent read-only replay of saved query-decoder evidence; no refitting."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import time
from datetime import datetime

resource.setrlimit(resource.RLIMIT_CPU, (35, 35))
START = time.perf_counter()
import numpy as np

ROOT = Path("/tmp/hepta-continuation-67ad8f/query_decoder")
INPUT = Path("/tmp/hepta-continuation-67ad8f/inputs")
OUT = Path(__file__).resolve().parent
SEEDS = (65201, 65203, 65209)
GRAPHS = ("no_cross", "dense", "ring16", "cut_b")
HEADS = ("affine4", "query5", "gated8", "gated8_centered")
LAMBDAS = (0.0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, .01, 1.0)
fresh_ids = (131601, 131603, 131609)
fresh_oods = (141601, 141603, 141609)
count = dict(source_files=0, input_git_blobs=0, candidate_files=0,
             grid_validation_losses=0, selections=0, selected_train_losses=0,
             fresh_records=0, paired_comparisons=0, fresh_data_reproduced=0,
             forward_checks=0, counterfactual_forward_checks=0,
             full_batch_fallbacks=0, forward_episodes=0, task_refits=0)
max_difference = {}
stationarity = []
batch_rounding = []
group_summaries = []


def check(value, label):
    if not value:
        raise AssertionError(label)


def rawsha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def loadjson(path):
    return json.loads(Path(path).read_text())


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


def same(a, b, label):
    check(a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes(), label)


def near(a, b, label):
    aa, bb = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    check(aa.shape == bb.shape and np.isfinite(aa).all() and np.isfinite(bb).all(), label + " shape/finite")
    diff = float(np.max(np.abs(aa-bb))) if aa.size else 0.
    max_difference[label] = max(max_difference.get(label, 0.), diff)
    check(np.all(np.abs(aa-bb) <= 1e-12*(1+np.abs(bb))), label + " values")


def mse(prediction, target):
    return float(np.mean((prediction.astype(np.float64)-target)**2))


def statistics(a):
    mean = float(np.mean(a))
    se = float(np.std(a, ddof=1)/np.sqrt(len(a)))
    return dict(mean=mean, standard_error=se,
                descriptive_normal_95_interval=[mean-1.96*se, mean+1.96*se])


def make_graphs():
    identity = np.eye(8, dtype=np.int8)
    ring = identity.copy()
    for j in range(8):
        ring[j,(j+1)%8] = ring[j,(j-1)%8] = 1
    cut = np.ones((8,8), dtype=np.int8)
    cut[:,1] = 0
    cut[1,1] = 1
    return {"no_cross":identity, "dense":np.ones((8,8), dtype=np.int8),
            "ring16":ring, "cut_b":cut}


def normalizers(h, q, head):
    blocks = [h[q==-1], h[q==1]] if head=="gated8_centered" else [h]
    center = np.vstack([b.astype(np.float64).mean(axis=0) for b in blocks]).astype(np.float32)
    scale = np.vstack([np.maximum(b.astype(np.float64).std(axis=0), 1e-6) for b in blocks]).astype(np.float32)
    return center, scale


def design(h, q, head, center, scale):
    check(h.dtype==np.float32 and q.dtype==np.float32, "FP32 input features/query")
    check(np.all((q==-1)|(q==1)), "query sign contract")
    dimension = {"affine4":4, "query5":5, "gated8":8, "gated8_centered":8}[head]
    x = np.zeros((len(q), dimension), dtype=np.float32)
    penalty = np.ones(dimension, dtype=np.float64)
    if head == "gated8_centered":
        for group, sign in enumerate((-1,1)):
            rows = q==sign
            x[rows, 4*group:4*group+3] = (h[rows]-center[group])/scale[group]
            x[rows, 4*group+3] = np.float32(1)
        penalty[[3,7]] = 0.
    else:
        x[:,:3] = (h-center[0])/scale[0]
        x[:,-1] = np.float32(1)
        penalty[-1] = 0.
        if head=="query5":
            x[:,3] = q
            penalty[3] = 0.
        elif head=="gated8":
            x[:,3:6] = q[:,None]*x[:,:3]
            x[:,6] = q
            penalty[6] = 0.
    check(np.isfinite(x).all(), "finite independent design")
    return x, penalty


manifest_raw = (INPUT.parent/"UPSTREAM_INPUTS.json").read_bytes()
check(hashlib.sha1(b"blob "+str(len(manifest_raw)).encode()+b"\0"+manifest_raw).hexdigest()
      == "2c1622fd47a905f406c5dc0ab8422bfb805ddcdb", "published manifest Git blob")
manifest = json.loads(manifest_raw)
check(manifest["commit"]=="951e6f06b6b5a0595a3714df7767426f8e71c546", "upstream commit")
check(len(manifest["files"])==len({r["path"] for r in manifest["files"]})==120, "input set")
for row in manifest["files"]:
    raw = (INPUT/row["path"]).read_bytes()
    check(len(raw)==row["bytes"], "upstream size "+row["path"])
    check(hashlib.sha256(raw).hexdigest()==row["sha256"], "upstream SHA "+row["path"])
    check(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob_sha1"],
          "upstream Git blob "+row["path"])
    count["input_git_blobs"] += 1

source_seal = loadjson(ROOT/"fit/SOURCE_SEAL.json")
check(len(source_seal["files"])==124, "source seal cardinality")
for name, expected in source_seal["files"].items():
    prefix, relative = name.split("/",1)
    check(prefix in ("upstream","study"), "source seal prefix")
    actual = (INPUT if prefix=="upstream" else ROOT)/relative
    check(rawsha(actual)==expected, "source seal "+name)
    count["source_files"] += 1
check(source_seal["files"]["study/query_decoder.py"]==
      "94686d588feb9f282f5f1501d890bd3e5aae4bc75a5425722f73ce94cf8ea565", "reviewed code")
check(source_seal["files"]["study/PROTOCOL.md"]==
      "2486fddeb281fbb0c2a0448fa40fb848358fe3d5ca14ed6a753473f82ecabf76", "reviewed protocol")
check(source_seal["files"]["study/INDEPENDENT_DESIGN_REVIEW.md"]==
      "b348347a370071e795d0bb3477bf13bdf0e43faf173c83b07e1cce5db9542101", "reviewed design")
sealed = loadjson(ROOT/"fit/CANDIDATES_SEAL.json")
check(len(sealed["files"])==113, "candidate seal cardinality")
for name, digest in sealed["files"].items():
    check(rawsha(ROOT/"fit"/name)==digest, "candidate SHA "+name)
    count["candidate_files"] += 1
marker = loadjson(ROOT/"fresh/FRESH_DATA_ACCESS_STARTED.json")
check(marker["candidate_seal_sha256"]==rawsha(ROOT/"fit/CANDIDATES_SEAL.json"), "fresh seal binding")
check(tuple(marker["id_seeds"])==fresh_ids and tuple(marker["ood_seeds"])==fresh_oods
      and marker["episodes_per_split"]==1024, "fresh preregistered IDs")
check(datetime.fromisoformat(source_seal["sealed_at_utc"]) <
      datetime.fromisoformat(sealed["sealed_at_utc"]) <
      datetime.fromisoformat(marker["started_at_utc"]), "seal chronology")
fit = loadjson(ROOT/"fit/FIT.json")
ev = loadjson(ROOT/"fresh/EVALUATION.json")
check(fit["status"]==ev["status"]=="complete", "successful result status")
check(fit["counts"]=={"forward_calls":39,"forward_episodes":2424,"head_fits":384}, "fit counters")
check(ev["counts"]=={"forward_calls":24,"forward_episodes":24576,"head_fits":0} and ev["fit_calls"]==0,
      "fresh counters and no fits")
fit_rows = {(r["seed"],r["graph"],r["decoder"]):r for r in fit["records"]}
eval_rows = {(r["seed"],r["distribution"],r["graph"],r["decoder"]):r for r in ev["records"]}
pair_rows = {(r["seed"],r["distribution"],r["graph"],r["difference"]):r for r in ev["paired_differences"]}
check(len(fit_rows)==48 and len(eval_rows)==96 and len(pair_rows)==72, "complete unique cases")

source = INPUT/"qualification/hcsn_continuation_20261205/dynamic_network"
sys.path[:0] = [str(source),str(source/"deployment_precision")]
from backend import Network32
from experiment import data
from model import initialize
model = Network32("hcsn")
graphs = make_graphs()


def masked_params(seed, graph):
    p = arrays(source/f"standardized_fp32_readout/fp32_run/{seed}_hcsn_standardized_fp32.npz")
    initialized = initialize(seed)
    values = {key:p[key].copy() for key in ("input","bias","recurrent")}
    for key in values:
        same(values[key], initialized[key].astype(np.float32), "fixed initializer "+key)
    mask = np.zeros((8,5),dtype=np.float32)
    mask[0,:2] = 1
    mask[1,2:4] = 1
    mask[7,4] = 1
    values["input"] *= mask
    values["recurrent"] *= np.repeat(graphs[graph],3,axis=1).astype(np.float32)
    values["readout"] = np.zeros(24,dtype=np.float32)
    values["offset"] = np.zeros(1,dtype=np.float32)
    return values


def replay(seed, graph, x, saved, label):
    n = min(8,len(x))
    check(saved.shape==(len(x),3) and saved.dtype==np.float32, label+" saved shape")
    run = model.forward(masked_params(seed,graph),x[:n])
    count["forward_episodes"] += n
    got = run["features"][:,21:24].copy()
    check(run["mass_error"]<=1e-4 and run["minimum_state"]>=-1e-7, label+" physical invariants")
    if got.tobytes()!=saved[:n].tobytes():
        # Different batch GEMM shapes can change FP32 summation. Resolve only
        # this concrete mismatch by replaying the originally declared batch.
        batch_rounding.append(dict(label=label,small_batch_max_abs=float(np.max(np.abs(got-saved[:n])))))
        run = model.forward(masked_params(seed,graph),x)
        count["forward_episodes"] += len(x)
        count["full_batch_fallbacks"] += 1
        got = run["features"][:,21:24].copy()
        same(got,saved,label+" full original batch")
    else:
        same(got,saved[:n],label+" eight-row prefix")
    count["forward_checks"] += 1


saved_candidates = {}
for si, seed in enumerate(SEEDS):
    original = arrays(source/f"task_run/data_{seed}.npz")
    xtrain, xvalid = original["train_x"].astype(np.float32), original["validation_x"].astype(np.float32)
    gates = arrays(ROOT/f"fit/{seed}_information_gates.npz")
    for graph in ("no_cross","cut_b"):
        base = xvalid[:8].copy()
        cb = base.copy();cb[:,:,2] *= np.float32(-1)
        for tag, xx in (("base32",base),("negate_b32",cb)):
            run = model.forward(masked_params(seed,graph),xx)
            same(run["features"][:,21:24].copy(),gates[graph+"_"+tag], "counterfactual stored "+tag)
            same(gates[graph+"_"+tag],gates[graph+"_base32"],"B information exclusion")
            count["counterfactual_forward_checks"]+=1;count["forward_episodes"]+=8
        if graph=="no_cross":
            ca=base.copy();ca[:,:,0] *= np.float32(-1)
            run=model.forward(masked_params(seed,graph),ca)
            same(run["features"][:,21:24].copy(),gates["no_cross_negate_a32"],"counterfactual A replay")
            same(gates["no_cross_negate_a32"],gates["no_cross_base32"],"A information exclusion")
            count["counterfactual_forward_checks"]+=1;count["forward_episodes"]+=8
    for graph in GRAPHS:
        features=arrays(ROOT/f"fit/{seed}_{graph}_features.npz")
        same(features["train_y64"],original["train_y"],"original train targets")
        same(features["validation_y64"],original["validation_y"],"original validation targets")
        same(features["train_q32"],xtrain[:,-1,4].copy(),"local train query")
        same(features["validation_q32"],xvalid[:,-1,4].copy(),"local validation query")
        replay(seed,graph,xtrain,features["train32"],f"{seed}-{graph}-train")
        replay(seed,graph,xvalid,features["validation32"],f"{seed}-{graph}-validation")
        for head in HEADS:
            row=fit_rows[(seed,graph,head)]
            c=arrays(ROOT/f"fit/{seed}_{graph}_{head}_candidate.npz")
            g=arrays(ROOT/f"fit/{seed}_{graph}_{head}_grid.npz")
            ctr,scl=normalizers(features["train32"],features["train_q32"],head)
            same(ctr,c["center32"],"train-only center")
            same(scl,c["scale32"],"train-only scale")
            same(c["mask"],graphs[graph],"fixed graph")
            tx,p=design(features["train32"],features["train_q32"],head,ctr,scl)
            vx,pv=design(features["validation32"],features["validation_q32"],head,ctr,scl)
            same(p,c["penalty"],"penalty contract");same(p,pv,"split penalty")
            same(g["weights64"].astype(np.float32),g["weights32"],"all weight casts")
            preds=np.asarray([vx@w for w in g["weights32"]])
            same(preds,g["validation_prediction32"],"all validation predictions")
            losses=np.asarray([mse(pred,features["validation_y64"]) for pred in preds])
            near(losses,g["validation_mse64"],"grid MSE arrays")
            near(losses,row["grid_validation_mse"],"grid MSE JSON")
            count["grid_validation_losses"]+=8
            selected=int(np.argmin(losses))
            check(selected==int(c["selected_index"])==row["selected_index"],"validation argmin")
            check(float(c["selected_lambda"])==row["selected_lambda"]==LAMBDAS[selected],"selected lambda")
            same(c["weights32"],g["weights32"][selected],"selected deployment weight")
            same(c["weights64"],g["weights64"][selected],"selected precast weight")
            near(mse(tx@c["weights32"],features["train_y64"]),row["train_mse"],"selected train MSE")
            near(losses[selected],row["validation_mse"],"selected validation MSE")
            near(g["singular64"][0],row["unregularized_singular_values"],"unregularized singular record")
            check(int(g["ranks"][0])==row["unregularized_rank"],"unregularized rank record")
            near(np.linalg.norm(c["weights32"].astype(np.float64)),row["selected_head_l2"],"head norm")
            check([int((features["train_q32"]==q).sum()) for q in (-1,1)]==row["train_branch_counts"],"train branch count")
            check([int((features["validation_q32"]==q).sum()) for q in (-1,1)]==row["validation_branch_counts"],"validation branch count")
            check(row["parameters"]==len(p) and row["normalizer_scalars"]==ctr.size+scl.size,"stored capacity")
            for lam,w in zip(LAMBDAS,g["weights64"]):
                xx=tx.astype(np.float64); yy=features["train_y64"]
                lhs=xx.T@(xx@w-yy)/len(yy)+lam*p*w
                objective=mse(xx@w,yy)+lam*float(np.dot(p*w,w))
                stationarity.append(dict(seed=seed,graph=graph,head=head,lambda_=lam,
                    gradient_half_inf=float(np.max(np.abs(lhs))),objective=objective))
            saved_candidates[(seed,graph,head)]=c
            count["selections"]+=1;count["selected_train_losses"]+=1

    for distribution,generator,amp in (("id",fresh_ids[si],1.),("ood",fresh_oods[si],1.5)):
        record=arrays(ROOT/f"fresh/{seed}_{distribution}_data.npz")
        x,y=data(generator,1024)
        x[:,:,[0,2]]*=amp;y*=amp;x=x.astype(np.float32)
        same(x,record["x32"],"fresh generator input")
        same(y,record["y64"],"fresh generator targets")
        q=x[:,-1,4].copy();same(q,record["q32"],"fresh local query")
        count["fresh_data_reproduced"]+=1
        for graph in GRAPHS:
            reference_sink=None;errors={}
            for head in HEADS:
                r=eval_rows[(seed,distribution,graph,head)]
                path=ROOT/"fresh"/r["artifact"]
                check(rawsha(path)==r["sha256"],"fresh artifact SHA")
                z=arrays(path);c=saved_candidates[(seed,graph,head)]
                same(z["y64"],y,"fresh candidate target");same(z["q32"],q,"fresh candidate Q")
                if reference_sink is None:
                    reference_sink=z["sink32"];replay(seed,graph,x,reference_sink,f"{seed}-{distribution}-{graph}")
                else:same(z["sink32"],reference_sink,"cached shared graph features")
                dx,p=design(z["sink32"],q,head,c["center32"],c["scale32"])
                pred=dx@c["weights32"];same(pred,z["prediction32"],"fresh deployed prediction")
                pred64=dx.astype(np.float64)@c["weights64"]
                same(pred64,z["prediction64_diagnostic"],"fresh precast diagnostic prediction")
                error=(pred.astype(np.float64)-y)**2
                same(error,z["squared_error64"],"fresh per-episode errors")
                near(error.mean(),r["mse"],"fresh MSE")
                for key,val in statistics(error).items():near(val,r["mse_summary"][key],"fresh statistic "+key)
                near(error[q<0].mean(),r["query_minus_mse"],"fresh minus MSE")
                near(error[q>0].mean(),r["query_plus_mse"],"fresh plus MSE")
                near(mse(pred64,y),r["precast64_diagnostic_mse"],"fresh precast MSE")
                near(np.mean(y*y),r["zero_predictor_mse"],"zero predictor MSE")
                check(r["episodes"]==1024 and r["mass_error"]<=1e-4 and r["minimum_state"]>=-1e-7,"fresh declared invariants")
                if graph in ("cut_b","no_cross"):
                    near(amp*amp*(1/6 if graph=="cut_b" else 1/3),r["population_bayes_lower_bound"],"Bayes floor")
                    check(r["finite_sample_gate_asserted"] is False,"no finite sample floor gate")
                errors[head]=error;count["fresh_records"]+=1
            for head in HEADS[1:]:
                r=pair_rows[(seed,distribution,graph,head+"_minus_affine4")]
                for key,val in statistics(errors[head]-errors["affine4"]).items():
                    near(val,r[key],"paired statistic "+key)
                count["paired_comparisons"]+=1

for distribution in ("id","ood"):
    for graph in GRAPHS:
        for head in HEADS:
            rows=[eval_rows[(seed,distribution,graph,head)] for seed in SEEDS]
            group_summaries.append(dict(distribution=distribution,graph=graph,decoder=head,
                mean_mse=float(np.mean([r["mse"] for r in rows])),
                seed_mse=[r["mse"] for r in rows],
                mean_query_minus_mse=float(np.mean([r["query_minus_mse"] for r in rows])),
                mean_query_plus_mse=float(np.mean([r["query_plus_mse"] for r in rows])),
                mean_precast64_mse=float(np.mean([r["precast64_diagnostic_mse"] for r in rows]))))
for phase in ("fit","fresh"):
    receipt=loadjson(ROOT/phase/"EXECUTION_RECEIPT.json")
    outer=loadjson(ROOT/(phase+"_outer_receipt.json"))
    check(receipt["status"]=="complete" and receipt["observed_linux_threads_after_numeric_initialization"]==1,"runtime thread/status")
    check(outer["exit_code"]==0 and outer["timeout"] is False and outer["numerical_threads"]==1,"outer status")
for name,digest in source_seal["files"].items():
    prefix,relative=name.split("/",1)
    check(rawsha((INPUT if prefix=="upstream" else ROOT)/relative)==digest,"unchanged after audit source")
for name,digest in sealed["files"].items():
    check(rawsha(ROOT/"fit"/name)==digest,"unchanged after audit candidates")
result=dict(status="independently_recomputed",counts=count,
            maximum_numeric_difference=max(max_difference.values(),default=0),
            maximum_numeric_difference_by_kind=max_difference,
            no_refitting=True, no_new_test_seeds=True,
            small_batch_rounding_observations=batch_rounding,
            max_precast_half_gradient_inf=max(r["gradient_half_inf"] for r in stationarity),
            precast_objective_diagnostics=stationarity,group_summaries=group_summaries,
            wall_seconds_including_numpy_import=time.perf_counter()-START,
            script_sha256=rawsha(__file__),
            source_seal_sha256=rawsha(ROOT/"fit/SOURCE_SEAL.json"),
            candidate_seal_sha256=rawsha(ROOT/"fit/CANDIDATES_SEAL.json"),
            evaluation_sha256=rawsha(ROOT/"fresh/EVALUATION.json"))
target=OUT/"INDEPENDENT_POSTRUN_REVIEW.json"
check(not target.exists(),"preserve earlier independent audit")
target.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
print(json.dumps({k:v for k,v in result.items() if k not in
                  ("precast_objective_diagnostics","group_summaries","maximum_numeric_difference_by_kind")},indent=2))
