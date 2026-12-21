"""Independent read-only verification of the ROG fixed-protocol reproduction.
This is a new reviewer implementation over existing arrays, not a restoration of
the unavailable old reviewer or component-diagnostic artifacts.
"""
from collections import Counter
from pathlib import Path
import gzip
import hashlib
import itertools
import json
import math
import platform
import sys
import time
import zipfile

import numpy as np

BASE = Path("/home/qian-qi/hepta-seven-cell-4f93-ordinary26")
ROOT = BASE / "regularization_v2_reproduction"
OUT = Path(__file__).resolve().parent
ARCH = BASE / "formal_v2_reproduction"
START = time.perf_counter()
PINS = {
    "SOURCE_MANIFEST.json": "5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331",
    "PROTOCOL.json": "fefd58050329868c3e3154d1f875317bb2a03e06e3de56f457b6dc316bcbad34",
    "FIT_SEAL.json": "11d982ca4adb9de48da51f8dc002a72499979deb9e4d47a86d590d876c34d0b0",
    "CALIBRATION_SEAL.json": "840325df70508471c5128acf7acf387cf0cbe727e10510b0377d19a0e40bb5d3",
    "RESULT.json": "28ec8a398350b1fd1e1ca5a34e9fdf9b37be0e8a979e98d7014170cbd6752546",
}
OLD_PINS = {
    "FIT_SEAL.json": "9f707acf1b67664a71d95f0a680f6cb12da38c07e3bf849122fb5d37b6b03080",
    "CALIBRATION_SEAL.json": "224c563326ee2a4b31c789b34525d1ac1be78775286f4e0b5de9b9ee39f3ef5d",
    "RESULT.json": "46f8b65b7c21220a8316ed68b9fb65d333a787d1032222ab429de0092ca0c2b1",
    "REPORT.json.gz": "25e055fede5b08dac9d1903725c30343b02f1ed4894fdc5133a9dcdbf35ee9a9",
}
OLD_PRIMARY = [-0.031375015017418295, -0.07253885879427263,
    -0.08387970508957698, -0.004457806854064383,
    -0.02114306096655677, -0.06801753364735497,
    -0.03798923041714286, -0.06586339612066477]
OLD_CAL_NLL = {
    "zero_jacobi": 0.6950287904799166, "zero_sequential": 0.6950108077811714,
    "reg_jacobi": 0.646859826789342, "reg_sequential": 0.6468636197449832,
    "ordinary26": 0.5995205059508477, "zero_frozen": 0.7097700337585107,
    "reg_frozen": 0.6890248858433043, "uniform": 0.6931471805599453}
OLD_ACCURACY = {"zero_jacobi": 0.52734375, "zero_sequential": 0.5296223958333334,
    "reg_jacobi": 0.6031901041666666, "reg_sequential": 0.6031901041666666,
    "ordinary26": 0.6575520833333334}
OLD_ALPHA_COUNTS = {"zero_jacobi": [1,23,0], "zero_sequential": [1,23,0],
    "reg_jacobi": [0,19,5], "reg_sequential": [0,19,5],
    "ordinary26": [0,10,14], "zero_frozen": [3,21,0], "reg_frozen": [0,17,7]}
CHECKS, ERRORS, COUNTS = Counter(), Counter(), Counter()
HASHES = {}

def require(test, label):
    if not test:
        raise AssertionError(label)
    CHECKS[label] += 1

def digest_bytes(raw):
    return hashlib.sha256(raw).hexdigest()

def sha(path):
    path = Path(path)
    if path not in HASHES:
        HASHES[path] = digest_bytes(path.read_bytes())
    return HASHES[path]

def read(path):
    path = Path(path)
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

def close(a, b, name):
    a, b = np.asarray(a), np.asarray(b)
    require(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), name + "_finite")
    error = float(np.max(np.abs(a-b))) if a.size else 0.0
    ERRORS[name] = max(ERRORS[name], error)
    require(error <= 3e-12 * max(1.0, float(np.max(np.abs(b))) if b.size else 0), name)

def arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {key: z[key].copy() for key in z.files}

def index(directory, pin):
    require(sha(directory / "INDEX.json") == pin, "case_index_pin")
    manifest = read(directory / "INDEX.json")["files"]
    actual = {str(p.relative_to(directory)) for p in directory.rglob("*")
              if p.is_file() and p.name != "INDEX.json"}
    require(actual == set(manifest), "case_index_exact_file_set")
    for name, entry in manifest.items():
        p = directory / name
        require(p.stat().st_size == entry["bytes"] and sha(p) == entry["sha256"], "case_file_hash")

def metrics(margin, labels):
    loss = np.logaddexp(0.0, -(2*labels-1)*margin)
    probability = np.exp(-np.logaddexp(0.0, -margin))
    error = float(np.mean((margin > 0) != labels))
    return dict(nll=float(np.mean(loss)), brier=float(np.mean((probability-labels)**2)),
                error=error, accuracy=1-error)

def features(episodes):
    context = episodes[:, 0, 2:]
    first = episodes[:, 0, :2]
    return np.column_stack((first, context,
        (context[:, :, None]*first[:, None, :]).reshape(-1,6)))

def panel(path):
    d = arrays(path)
    require(np.array_equal(d["features"], features(d["episodes"])), "public_feature_binding")
    require(d["episodes"].shape == (len(d["labels"]),6,5), "episode_shape")
    return d

def predict(v, episodes):
    context = episodes[:, 0, 2:]
    if "beta" in v:
        block = np.column_stack((np.ones(len(episodes)), episodes[:,:,:2].reshape(-1,12)))
        out = np.empty(len(episodes))
        for task in (0,1):
            mask = context[:,task] == 1
            out[mask] = block[mask] @ v["beta"][task*13:(task+1)*13]
        return out
    p = {key.removeprefix("pred_params__"): value for key,value in v.items()
         if key.startswith("pred_params__")}
    h = np.zeros((len(episodes),6))
    sigmoid = lambda a: np.exp(-np.logaddexp(0.0,-a))
    for x in episodes.transpose(1,0,2):
        z = sigmoid(x @ p["Wz"] + h @ p["Uz"] + p["bz"])
        r = sigmoid(x @ p["Wr"] + h @ p["Ur"] + p["br"])
        proposal = np.tanh(x @ p["Wn"] + (r*h) @ p["Un"] + p["bn"])
        h = (1-z)*h + z*proposal
    hidden = np.tanh(np.column_stack((h,np.zeros(len(h)))) @ p["Wh"] + p["bh"])
    logits = hidden @ p["Wy"] + p["by"] + features(episodes) @ v["mem_weight"] + v["mem_bias"]
    return logits[:,1]-logits[:,0]

def phase_receipt(directory, phase):
    require(not (directory/"FAILURE.json").exists(), "phase_no_failure_receipt")
    receipt, intent = read(directory/"RESULT.json"), read(directory/"INTENT.json")
    require(receipt["status"]=="completed" and receipt["phase"]==phase, "phase_completed")
    require(receipt["source_pin"]==PINS["SOURCE_MANIFEST.json"] and
            receipt["protocol_sha256"]==PINS["PROTOCOL.json"], "phase_source_protocol")
    require(receipt["postchecks"]==dict(source="passed",origins="passed",upstream="passed"), "phase_all_postchecks")
    require(receipt["intent_pin"]==sha(directory/"INTENT.json"), "phase_intent_hash")
    return receipt, intent

def seal(name, phase):
    body = read(ROOT/name)
    binding = body["phase_binding"]
    directory = ROOT/"PHASE_RUNS"/binding["label"]
    receipt, intent = phase_receipt(directory,phase)
    require(binding["intent_pin"]==sha(directory/"INTENT.json"), "seal_intent_hash")
    require(receipt["artifact"]==dict(path=name,sha256=sha(ROOT/name)), "seal_original_artifact")
    require(sha(ROOT/binding["prepared_path"])==binding["prepared_pin"], "seal_prepared_hash")
    require(dict(read(ROOT/binding["prepared_path"]),status="completed",phase_binding=binding)==body,
            "seal_equals_prepared_after_postchecks")
    require(intent["fit_pin"]==body.get("fit_pin") and
            intent["calibration_pin"]==body.get("calibration_pin"), "seal_external_upstream_pins")
    return body

before = {str(p.relative_to(ROOT)): sha(p) for p in ROOT.rglob("*") if p.is_file()}
for name, pin in PINS.items():
    require(sha(ROOT/name)==pin,"expected_external_pin")
p, source = read(ROOT/"PROTOCOL.json"), read(ROOT/"SOURCE_MANIFEST.json")
require(len(source["files"])==141, "source_141_files")
for name, item in source["files"].items():
    path = ROOT/"source"/name
    require(path.stat().st_size==item["bytes"] and sha(path)==item["sha256"], "source_file_hash")
require(source["protocol_sha256"]==PINS["PROTOCOL.json"], "source_protocol_pin")
require(p["seeds"]==list(range(2026122201,2026122209)) and
        p["correlations"]==[-0.6,0.0,0.6] and p["case_count"]==24, "fixed_case_design")
arms = ["zero_jacobi","zero_sequential","reg_jacobi","reg_sequential",
        "ordinary26","zero_frozen","reg_frozen"]
require(p["arms"]==arms and p["sampling_unit"]=="seed" and
        p["primary"]=="new_task_calibrated_nll_regularization_main_effect", "fixed_arms_primary_unit")
fit, cal, result = seal("FIT_SEAL.json","seal-fit"), seal("CALIBRATION_SEAL.json","calibrate"), seal("RESULT.json","confirm")
require(result["fit_pin"]==PINS["FIT_SEAL.json"] and
        result["calibration_pin"]==PINS["CALIBRATION_SEAL.json"], "final_upstream_identity")
require(sha(ROOT/"REPORT.json.gz")==result["report_pin"], "report_pin")
report = read(ROOT/"REPORT.json.gz")
require(report["sampling_unit"]=="seed", "report_sampling_unit")
cases = [dict(index=i*3+j,seed=s,rho=j,name=f"{s}-{j}")
         for i,s in enumerate(p["seeds"]) for j in range(3)]
for sealed in (fit,cal,result):
    require([x["case"] for x in sealed["cases"]]==cases, "complete_case_registry")

recovery = read(BASE/"RECOVERY_RESULT.json")
require(recovery["status"]=="completed" and not recovery["new_independent_confirmation"] and
        not recovery["original_results_replaced"] and not recovery["parameter_tuning"], "explicit_reproduction_scope")
require(not (BASE/"RECOVERY_FAILURE.json").exists(), "recovery_no_failure")
require(sha(BASE/"REPRODUCE.py")==recovery["script_sha256"], "recovery_driver_hash")
require(all(x["exit_code"]==0 for x in recovery["completed_phases"]), "all_driver_phases_exit_zero")
parts = [x["indices"] for x in recovery["completed_phases"] if x["phase"]=="fit"]
require(len(parts)==4 and sorted(sum(parts,[]))==list(range(24)) and
        len(set(sum(parts,[])))==24, "disjoint_four_fit_partitions")
for row in recovery["completed_phases"]:
    label = row["phase"] if row["indices"] is None else "fit-"+"-".join(map(str,row["indices"]))
    receipt = read(BASE/"recovery_logs"/(label+".receipt.json"))
    require(receipt==row, "driver_receipt_binding")
    for stream in ("stdout","stderr"):
        require(sha(BASE/"recovery_logs"/(label+"."+stream+".log"))==row[stream+"_sha256"], "driver_log_hash")

N = lambda n,c,sequential,gamma: c*(n*(4474+22*sequential)+278)+1265*n+302*c*(gamma>0)+302
O = lambda n,s: 54*n+s*(53*n+52)+26
expected_mac = dict(zero_frozen=N(64,64,0,0), reg_frozen=N(64,64,0,.1),
    zero_jacobi=N(88,128,0,0), zero_sequential=N(88,128,1,0),
    reg_jacobi=N(88,128,0,.1), reg_sequential=N(88,128,1,.1),
    ordinary_source=O(64,128), ordinary26=O(88,256))
training, alpha_calls = Counter(), Counter()
alphas = {a:[] for a in arms}
scores = {}
fit_labels = set()
for number,case in enumerate(cases):
    name=case["name"]
    fdir,cdir,qdir=(ROOT/phase/name for phase in ("fit","calibration","confirmation"))
    for directory,sealed in ((fdir,fit),(cdir,cal),(qdir,result)):
        index(directory,sealed["cases"][number]["index_pin"])
    phase=fit["cases"][number]["fit_phase"]
    fit_labels.add(phase["phase"])
    original,intent=phase_receipt(ROOT/"PHASE_RUNS"/phase["phase"],"fit")
    require(sha(ROOT/"PHASE_RUNS"/phase["phase"]/"RESULT.json")==phase["result_pin"],"fit_phase_result_pin")
    require(phase["case_result"] in original["value"] and phase["case_result"]["case"]==case,"fit_case_binding")
    require(phase["case_result"]["index_pin"]==sha(fdir/"INDEX.json") and
            phase["case_result"]["record_pin"]==sha(fdir/"RECORD.json"),"fit_case_artifacts")
    old,new=(panel(fdir/"panels"/(label+".npz")) for label in ("old","new"))
    require(len(old["labels"])==64 and len(new["labels"])==24,"training_panel_sizes")
    COUNTS["training_labels"]+=88
    replay={k:np.concatenate((old[k],new[k])) for k in old}
    models={a:arrays(fdir/row["path"]) for a,row in read(fdir/"MODELS.json").items()}
    require(set(models)==set(expected_mac),"all_checkpoint_arms")
    case_cost=Counter()
    for arm in expected_mac:
        trace=read(fdir/("TRACE_"+arm+".json.gz"))
        events=Counter()
        for event in trace["events"]:
            events.update({k:v for k,v in event.items() if k!="operation"})
        require(dict(events)==trace["costs"],"training_events_equal_ledger")
        require(events["dense_mac"]==expected_mac[arm],"independent_training_mac_formula")
        warm=arm in ("zero_frozen","reg_frozen","ordinary_source")
        require(events["gradient_loss_rows"]==(8192 if warm else 22528),"gradient_row_budget")
        data=old if warm else replay
        raw=predict(models[arm],data["episodes"])
        loss=np.logaddexp(0,-(2*data["labels"]-1)*raw)
        task_loss=float(np.mean(loss)) if warm else float(.5*np.mean(loss[:64])+.5*np.mean(loss[64:]))
        close(task_loss,trace["final"]["prediction_loss"],"checkpoint_terminal_loss")
        params=[v for k,v in models[arm].items() if k in ("beta","mem_weight","mem_bias") or k.startswith("pred_params__")]
        norm=math.fsum(float(np.sum(v*v)) for v in params)
        gamma=.1 if arm.startswith(("reg_","ordinary")) else 0.
        close(task_loss+.5*gamma*norm,trace["final"]["objective"],"checkpoint_full_objective")
        case_cost.update(events)
    rec=read(fdir/"RECORD.json")
    require({"training_"+k:v for k,v in case_cost.items()}==
            {k:v for k,v in rec["costs"].items() if k.startswith("training_") and not k.startswith("training_information_")},
            "case_cost_aggregation")
    training.update(case_cost)
    margins=arrays(cdir/"MARGINS.npz")
    profiles=read(cdir/"PROFILES.json")
    panels=[panel(cdir/"panels"/f"task{t}.npz") for t in (0,1)]
    cx=np.concatenate([x["episodes"] for x in panels]);cy=np.concatenate([x["labels"] for x in panels])
    require(len(cy)==128 and np.array_equal(cy,margins["labels"]),"calibration_label_binding")
    COUNTS["calibration_labels"]+=128
    for arm in arms:
        raw,profile=margins[arm],profiles[arm]
        close(predict(models[arm],cx),raw,"calibration_checkpoint_forward")
        a,record=profile["alpha"],profile["calibration"]
        require(np.isfinite(a) and 0<=a<=1 and a==record["alpha"],"alpha_range_binding")
        alphas[arm].append(a)
        signed=(2*cy-1)*raw;scale=float(np.max(np.abs(raw)))
        derivative=lambda a:float(np.mean(-signed*np.exp(-np.logaddexp(0,a*signed))))/scale if scale else 0.
        for row in record["search_trace"]:
            close(derivative(row["alpha"]),row["normalized_derivative"],"alpha_derivative_trace")
        d=derivative(a)
        require(d>=-1e-10 if a==0 else d<=1e-10 if a==1 else abs(d)<=1e-10,"alpha_convex_KKT")
        losses=[]
        for row in record["candidate_losses"]:
            loss=metrics(row["alpha"]*raw,cy)["nll"];losses.append(loss)
            close(loss,row["nll"],"alpha_candidate_loss")
        selected=metrics(a*raw,cy)["nll"]
        close(selected,record["calibration_nll"],"alpha_selected_loss")
        require(selected<=min(losses)+3e-12 and record["bisection_iterations"]<=64,"alpha_fixed_optimizer_contract")
        alpha_calls[arm]+=len(record["search_trace"])
    qrec=read(qdir/"RECORD.json")
    for task,family in itertools.product((0,1),repeat=2):
        stem=f"task{task}-family{family}"
        data=panel(qdir/"panels"/(stem+".npz"))
        pred=arrays(qdir/"predictions"/(stem+".npz"));y=data["labels"]
        require(len(y)==64 and np.array_equal(y,pred["labels"]),"confirmation_label_binding")
        COUNTS["confirmation_labels"]+=64
        saved=next(x["scores"] for x in qrec["panels"] if x["input"]["name"]==stem)
        for arm in [*arms,"uniform"]:
            if arm!="uniform":
                close(predict(models[arm],data["episodes"]),pred[arm+"__raw"],"confirmation_checkpoint_forward")
                close(profiles[arm]["alpha"]*pred[arm+"__raw"],pred[arm+"__calibrated"],"fixed_alpha_application")
            for profile in ("raw","calibrated"):
                key=(case["seed"],case["rho"],task,family,arm,profile)
                require(key not in scores,"unique_confirmation_key")
                scores[key]=metrics(pred[arm+"__"+profile],y)
                for m,v in saved[arm+"__"+profile].items():
                    close(scores[key][m],v,"retained_panel_metric")
                if arm=="uniform":
                    close(scores[key]["nll"],math.log(2),"uniform_nll")
                    close(scores[key]["brier"],.25,"uniform_brier")
        if task==0:
            raw=pred["ordinary_source__raw"]
            close(predict(models["ordinary_source"],data["episodes"]),raw,"ordinary_warm_forward")
            for m,v in saved["ordinary_source__raw"].items():
                close(metrics(raw,y)[m],v,"ordinary_warm_metric")
            COUNTS["ordinary_source_diagnostics"]+=1

expected=set(itertools.product(p["seeds"],range(3),(0,1),(0,1),[*arms,"uniform"],("raw","calibrated")))
require(set(scores)==expected and len(scores)==1536,"full_1536_cartesian_product")
require(len(fit_labels)==4,"four_fit_phase_receipts")
seen=set()
for row in report["all_panel_scores"]:
    key=tuple(row[k] for k in ("seed","rho","task","family","arm","profile"))
    require(key not in seen,"unique_report_key");seen.add(key)
    for m in ("nll","brier","error","accuracy"):
        close(scores[key][m],row[m],"reported_panel_metric")
require(seen==expected,"report_full_cartesian_product")
by_seed={}
for seed,task,profile,arm in itertools.product(p["seeds"],(0,1),("raw","calibrated"),[*arms,"uniform"]):
    value={m:float(np.mean([scores[(seed,rho,task,family,arm,profile)][m]
          for rho,family in itertools.product(range(3),(0,1))])) for m in ("nll","brier","error","accuracy")}
    by_seed[(seed,task,profile,arm)]=value
    for m,v in value.items():
        close(v,report["by_seed"][str(seed)][f"{task}:{profile}:{arm}"][m],"seed_six_panel_mean")
effects={}
for task,profile,m in itertools.product((0,1),("raw","calibrated"),("nll","brier","error")):
    found={}
    for seed in p["seeds"]:
        value=lambda a:by_seed[(seed,task,profile,a)][m]
        zj,zs,rj,rs=map(value,arms[:4])
        c={"regularization":((rj-zj)+(rs-zs))/2,
           "order":((rs-rj)+(zs-zj))/2,"interaction":(rs-rj)-(zs-zj)}
        for arm in arms[:4]:
            c[arm+"_minus_ordinary"]=value(arm)-value("ordinary26")
            c[arm+"_minus_uniform"]=value(arm)-value("uniform")
            if task==0:c[arm+"_minus_frozen"]=value(arm)-value(arm.split("_")[0]+"_frozen")
        for k,v in c.items():found.setdefault(k,{})[str(seed)]=v
    stored=report["effects"][f"task{task}:{profile}:{m}"]
    for k,vector in found.items():
        close(list(vector.values()),[stored[k]["by_seed"][str(s)] for s in p["seeds"]],"paired_seed_contrast")
        close(np.mean(list(vector.values())),stored[k]["mean"],"eight_seed_effect_mean")
    effects[f"task{task}:{profile}:{m}"]=found
primary=effects["task1:calibrated:nll"]["regularization"]
close(list(primary.values()),OLD_PRIMARY,"original_primary_seed_values")
close(np.mean(list(primary.values())),-0.04815807586338146,"original_primary_mean")
close(list(primary.values()),[result["primary"]["by_seed"][str(s)] for s in p["seeds"]],"result_primary_seed_binding")
require(sum(x<0 for x in primary.values())==result["primary"]["negative"]==8,"primary_all_eight_negative")
close(np.mean(list(primary.values())),result["primary"]["mean"],"result_primary_mean_binding")
grand={f"task{t}:{pr}":{a:{m:float(np.mean([by_seed[(s,t,pr,a)][m] for s in p["seeds"]]))
       for m in ("nll","brier","accuracy")} for a in [*arms,"uniform"]}
       for t,pr in itertools.product((0,1),("raw","calibrated"))}
for arm,value in OLD_CAL_NLL.items():
    close(grand["task1:calibrated"][arm]["nll"],value,"original_calibrated_nll")
for arm,value in OLD_ACCURACY.items():
    close(grand["task1:calibrated"][arm]["accuracy"],value,"original_calibrated_accuracy")
alpha_summary={arm:dict(zero=sum(a==0 for a in v),interior=sum(0<a<1 for a in v),
    one=sum(a==1 for a in v),mean=float(np.mean(v))) for arm,v in alphas.items()}
for arm,counts in OLD_ALPHA_COUNTS.items():
    require([alpha_summary[arm][k] for k in ("zero","interior","one")]==counts,"original_alpha_boundary_counts")
reg_vs_ordinary={}
for arm in ("reg_jacobi","reg_sequential"):
    vector=effects["task1:calibrated:nll"][arm+"_minus_ordinary"]
    require(sum(x>0 for x in vector.values())==8,"reg_worse_than_ordinary_all_eight_seeds")
    reg_vs_ordinary[arm]=dict(by_seed=vector,mean=float(np.mean(list(vector.values()))),
                            negative=0,equal=0,positive=8)
main_effects={k:{name:float(np.mean(list(v.values()))) for name,v in values.items()
    if name in ("regularization","order","interaction")} for k,values in effects.items()}
close(main_effects["task1:calibrated:nll"]["order"],-7.094871552038029e-06,"original_order_main_effect")
close(main_effects["task1:calibrated:nll"]["interaction"],2.177565438651885e-05,"original_interaction")
for k,v in training.items():
    require(fit["costs"]["fit_training_"+k]==v,"fit_cost_totals")
require(training["dense_mac"]==5790411072 and training["gradient_loss_rows"]==3293184,"original_training_mac_and_rows")
require(dict(COUNTS)==dict(training_labels=2112,calibration_labels=3072,
    confirmation_labels=6144,ordinary_source_diagnostics=48),"original_label_and_diagnostic_counts")
for arm,calls in alpha_calls.items():
    require(cal["costs"]["alpha_"+arm+"_derivative_calls"]==calls and
            cal["costs"]["alpha_"+arm+"_dense_mac"]==128*calls,"alpha_search_cost")
cal_forward=sum(v for k,v in cal["costs"].items() if k.startswith("calibration_prediction_") and k.endswith("_dense_mac"))
confirm_forward=sum(v for k,v in result["costs"].items()
    if (k.startswith("confirmation_prediction_") or k.startswith("ordinary_source_diagnostic_")) and k.endswith("_dense_mac"))
require(cal_forward==23377920 and confirm_forward==46835712,"original_inference_mac")
require(sum(alpha_calls.values())*128==965120,"original_alpha_search_mac")
require(result["native_calls"]==0,"no_native_training_calls")

archive_receipt=read(ARCH/"ARCHIVE_RESULT.json")
archive_manifest=read(ARCH/"ARCHIVE_MANIFEST.json")
archive_path=ARCH/archive_receipt["archive_name"]
require(sha(archive_path)==archive_receipt["archive_sha256"] and
        archive_path.stat().st_size==archive_receipt["archive_bytes"],"archive_identity")
require(sha(ARCH/"ARCHIVE_MANIFEST.json")==archive_receipt["manifest_sha256"],"archive_manifest_identity")
with zipfile.ZipFile(archive_path) as z:
    names=z.namelist()
    require(len(names)==len(set(names))==archive_receipt["zip_entries"],"archive_unique_members")
    require(set(names)==set(archive_manifest["files"])|{"ARCHIVE_MANIFEST.json"},"archive_complete_file_set")
    require(z.read("ARCHIVE_MANIFEST.json")==(ARCH/"ARCHIVE_MANIFEST.json").read_bytes(),"embedded_archive_manifest")
    for name,item in archive_manifest["files"].items():
        raw=z.read(name)
        require(len(raw)==item["bytes"] and digest_bytes(raw)==item["sha256"],"archive_payload_hash")
    prefixes=[name.removesuffix("SOURCE_MANIFEST.json") for name,item in archive_manifest["files"].items()
              if name.endswith("/SOURCE_MANIFEST.json") and item["sha256"]==PINS["SOURCE_MANIFEST.json"]]
    require(len(prefixes)==1,"archive_single_study_prefix")
    for name,pin in before.items():
        raw=z.read(prefixes[0]+name)
        require(digest_bytes(raw)==pin,"archive_contains_current_study_file")
require(len(archive_manifest["files"])==archive_receipt["payload_files"]==1197,"archive_payload_count")
require(sum(x["bytes"] for x in archive_manifest["files"].values())==archive_receipt["payload_bytes"],"archive_payload_bytes")
after={str(x.relative_to(ROOT)):digest_bytes(x.read_bytes()) for x in ROOT.rglob("*") if x.is_file()}
require(before==after,"study_all_files_unchanged_after_review")

summary={
 "schema":"hepta.regularization-v2.rog-independent-readback.v1","status":"PASS",
 "review_date_client":"2026-12-20","source_pins":PINS,"report_pin":result["report_pin"],
 "original_seal_pins_for_comparison":OLD_PINS,
 "method":"Independent NumPy checkpoint forward, metrics, convex alpha checks, seed contrasts, cost formulas and ZIP payload validation; no project execution imports, generation or fitting.",
 "study_files_unchanged":len(before),"verified_source_files":len(source["files"]),
 "case_count":24,"seed_count":8,"sampling_unit":"seed","confirmation_keys":len(scores),
 "counts":dict(COUNTS),"checks":dict(CHECKS),"maximum_absolute_differences":dict(ERRORS),
 "primary_by_seed":primary,"primary_mean":float(np.mean(list(primary.values()))),
 "grand_means":grand,"main_effects":main_effects,"reg_vs_ordinary":reg_vs_ordinary,
 "alpha_summary":alpha_summary,
 "known_original_scalar_comparison":{"basis":"Values retained by the previous independent review and original execution summary, not inaccessible original arrays.",
     "original_primary_by_seed":OLD_PRIMARY,"original_new_calibrated_nll":OLD_CAL_NLL,
     "original_new_calibrated_accuracy":OLD_ACCURACY,
     "primary_exact_float_equality":list(primary.values())==OLD_PRIMARY,
     "new_calibrated_nll_exact_float_equality":all(grand["task1:calibrated"][a]["nll"]==v for a,v in OLD_CAL_NLL.items()),
     "maximum_primary_abs_difference":ERRORS["original_primary_seed_values"],
     "maximum_calibrated_nll_abs_difference":ERRORS["original_calibrated_nll"]},
 "costs":{"training_dense_mac":training["dense_mac"],"training_gradient_rows":training["gradient_loss_rows"],
     "calibration_forward_dense_mac":cal_forward,"confirmation_forward_dense_mac":confirm_forward,
     "calibration_alpha_dense_mac":sum(alpha_calls.values())*128,
     "reproduction_driver_wall_seconds":recovery["wall_ns"]/1e9,
     "reproduction_driver_child_user_cpu_seconds":recovery["child_user_cpu_seconds"],
     "reproduction_driver_child_system_cpu_seconds":recovery["child_system_cpu_seconds"]},
 "archive":archive_receipt,
 "provenance":{"recovery_protocol_sha256":sha(BASE/"RECOVERY_PROTOCOL.json"),
     "recovery_result_sha256":sha(BASE/"RECOVERY_RESULT.json"),
     "recovery_driver_sha256":sha(BASE/"REPRODUCE.py"),
     "archive_readme_sha256":sha(ARCH/"README.md"),
     "reviewer_script_sha256":sha(Path(__file__)),
     "python":sys.version,"numpy":np.__version__,"platform":platform.platform(),
     "review_wall_seconds":time.perf_counter()-START},
 "research_samples_generated_by_reviewer":0,"fit_calls_by_reviewer":0,
 "new_alpha_fits_by_reviewer":0,"native_calls_by_reviewer":0,
 "limitations":[
     "The original results were already known. This is a deterministic fixed-protocol reproduction, not a new independent confirmation.",
     "Original full arrays and archive remain inaccessible. Matching source and retained scalar results does not establish byte identity of old and new model/panel/prediction artifacts.",
     "New fit/calibration/result/report pins differ; this independent review does not attribute every byte difference to a specific runtime or serialization cause.",
     "No old component-diagnostic artifact or reviewer file was restored or recreated. No component deletion study was run here.",
     "Phase receipts are checked for internal/external bindings and successful postchecks; this is not a forensic attestation of the remote host.",
     "Dense MAC/operator counts are their declared scope; driver wall/CPU excludes initial transfer and later packaging. Reviewer computation is separate.",
     "Eight seeds remain the statistical unit; no new p value, independent seed replication, adoption or RSI qualification is claimed."
 ]}
path=OUT/"INDEPENDENT_REVIEW_RESULT.json"
with path.open("x") as f:json.dump(summary,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
print(json.dumps({"status":summary["status"],"review_result":str(path),"review_result_sha256":sha(path),
 "reviewer_script_sha256":summary["provenance"]["reviewer_script_sha256"],
 "primary":summary["primary_mean"],"original_comparison":summary["known_original_scalar_comparison"],
 "new_task_nll":{a:v["nll"] for a,v in grand["task1:calibrated"].items()},
 "reg_vs_ordinary":reg_vs_ordinary,"max_metric_difference":ERRORS["reported_panel_metric"],
 "max_forward_difference":max(ERRORS["calibration_checkpoint_forward"],ERRORS["confirmation_checkpoint_forward"]),
 "source_files":141,"study_files_unchanged":len(before),"archive_payload_files":len(archive_manifest["files"]),
 "wall_seconds":summary["provenance"]["review_wall_seconds"]},ensure_ascii=False,indent=2))
