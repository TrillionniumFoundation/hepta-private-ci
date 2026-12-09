"""Score the preregistered four arms only after fully verifying the no-label forecast seal."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import struct
import sys
import time
import traceback

import numpy as np

ROOT = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
BLIND = ROOT / "native_future_block_head_blind_endpoints_v2"
ORIGINAL = ROOT / "native_same_cut_conditional_jacobian_v1/source/original/qualification/hcsn_continuation_20261207/clock_sensitivity"
OUT = Path(__file__).resolve().parent
PROTOCOL = "0c1659c8a387a8fd4083630608656dd13db9c5a0"
FIELDS = ("J", "risk_view0_family0", "risk_view0_family1", "risk_view1_family0", "risk_view1_family1", "mesh")
MODELS = (860201, 860203)
ARMS = (("baseline", "center", "W"), ("state_only", "plus_half", "W"), ("head_only", "center", "Wt"), ("joint", "plus_half", "Wt"))
SHAPES = {"W": (226,4), "Wt": (226,4), "S": (226,), "U": (4,), "Q": (4,), "theta": (), "block_delta": (4,4),
          "paired_full_feature": (2,64,4,226), "normalized_W": (2,64,4,4), "prediction_W": (2,64,4,4),
          "normalized_Wt": (2,64,4,4), "prediction_Wt": (2,64,4,4), "public_input": (4,104,5)}
PINNED_HEAD = {860201: {'D': '547d35fea7d5bd9906fbd9334d81b0f0f41e29c84e44fa254c22cfb0c2080f32', 'W': '10f438aab2915c0a64f4b9a909f8db82ebded728c22cbf1a8f5bea0195fe94da', 'Wt': '80ea37cd19d7f7fcbfb7b6a4aa82f979e6ff9c48bea3a4558aca6bb7faa96cb3'}, 860203: {'D': 'b40d5003447df7a376a0c5a6df16ab9041b57d72e27ba9dffb91e31e7e0c40f8', 'W': '38fc1bcf718bc34ca36d50dcd4906cb4e0afa45c4abc75e3fb5bebafbc585682', 'Wt': '04397089db818f887012db9cbecdead3324b8a16c8ffd3c9c09975470e2f30ce'}}
T = time.perf_counter_ns()
CPU = time.process_time_ns()
ledger = {}
diagnostics = {"original_file_read_bytes": 0, "verified_npz_files": 0, "verified_npz_fields": 0, "external_teacher_calls": 0,
               "checked_predictions": 0, "teacher_rows": [], "scored": [], "stage": "pre-label source binding"}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def require(test, message):
    if not test:
        raise ValueError(message)

def raw(path, digest, size=None):
    require(path.is_file() and not path.is_symlink(), str(path))
    data = path.read_bytes()
    require(sha(data) == digest and (size is None or len(data) == size), "original identity " + str(path))
    diagnostics["original_file_read_bytes"] += len(data)
    return data

def record(name, data):
    if not isinstance(data, bytes):
        data = (json.dumps(data, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()
    path = OUT / name
    with path.open("xb") as handle:
        require(handle.write(data) == len(data), "short write")
        handle.flush()
        os.fsync(handle.fileno())
    require(path.read_bytes() == data, "readback " + name)
    return {"file": name, "bytes": len(data), "sha256": sha(data)}

def evidence_npz(name, arrays):
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    data = stream.getvalue()
    with np.load(io.BytesIO(data), allow_pickle=False) as bundle:
        require(set(bundle.files) == set(arrays) and all(same(bundle[k], a) for k,a in arrays.items()), "originals " + name)
    return record(name, data)

def same(left, right):
    return left.shape == right.shape and left.dtype == right.dtype and left.tobytes() == right.tobytes()

def verified_npz(desc, expected, names):
    require(desc["path"] == expected and set(desc["fields"]) == set(names), "fixed file mapping " + expected)
    data = raw(BLIND / "results" / expected, desc["sha256"], desc["bytes"])
    with np.load(io.BytesIO(data), allow_pickle=False) as bundle:
        require(len(bundle.files) == len(names) and set(bundle.files) == set(names), "NPY roster")
        arrays = {k: bundle[k] for k in names}
    for k, a in arrays.items():
        d = desc["fields"][k]
        require(a.shape == SHAPES[k] and list(a.shape) == d["shape"] and a.dtype.str == d["dtype"] == "<f8", "type " + k)
        require(np.isfinite(a).all() and sha(a.tobytes()) == d["raw_sha256"], "word check " + k)
        a.setflags(write=False)
        diagnostics["verified_npz_fields"] += 1
    diagnostics["verified_npz_files"] += 1
    return arrays

def source_functions():
    path = ORIGINAL / "native_kinetics_v1/kinetic_readout.py"
    code = raw(path, "0e999ca1c132cadc894ed7b7146df207bac594da82d8c8620f429c5c5ceecdc2")
    body = ast.parse(code).body
    chosen = [v for v in body if isinstance(v, ast.FunctionDef) and v.name in ("evaluate", "empty_head_cost") or
              isinstance(v, ast.Assign) and any(isinstance(q, ast.Tuple) and [getattr(n,"id","") for n in q.elts] == ["RIDGE","MESH"] for q in v.targets)]
    require(len(chosen) == 3, "actual original evaluator and constants")
    model = {"np": np, "time": time}
    exec(compile(ast.Module(body=chosen, type_ignores=[]), str(path), "exec"), model)
    src = ORIGINAL / "dynamic_development/task_family.py"
    teacher = {"__name__": "frozen_public_teacher"}
    exec(compile(raw(src, "b14490c3873e1b5710214ab1abf681c61bad00f536338be1a7fbd7e1f3efd912"), str(src), "exec"), teacher)
    require(teacher["DT"] == .025 and len(teacher["FAMILIES"]) == 2, "actual public integration")
    return model, teacher

def six(metrics):
    return np.asarray([metrics["J"], *np.asarray(metrics["risk_view_family"]).flat, metrics["mesh"]])

def comparison(value, baseline):
    delta = six(value) - six(baseline)
    passed = bool(delta[0] < 0 and np.all(delta[1:] <= 0))
    return {"delta": delta.tolist(), "mixed_pass": passed, "all_six_strict": bool(np.all(delta < 0)),
            "failed_metrics": [name for i, name in enumerate(FIELDS) if (delta[i] >= 0 if i == 0 else delta[i] > 0)],
            "relative_delta": [(float(d / b) if b != 0 else None) for d, b in zip(delta, six(baseline))]}

def main():
    clock = {"wall_before_result_ns": None, "cpu_before_result_ns": None}
    pin = json.loads(Path(sys.argv[2]).read_bytes())
    seal = json.loads(raw(BLIND / "results/SEALED-FORECASTS.json", pin["seal"]["sha256"], pin["seal"]["bytes"]))
    receipt = json.loads(raw(BLIND / "EXECUTION.json", pin["execution"]["sha256"], pin["execution"]["bytes"]))
    require(receipt["status"] == "COMPLETE" and receipt["archives"]["pre_score_seal"] == pin["seal"] and
            receipt["child_returncode"] == 0 and receipt["pre_source_verified"] and receipt["post_source_verified"], "successful exact prior seal")
    require(seal["status"] == "ALL_48_BLIND_TRAJECTORIES_SEALED_NO_SCORING" and seal["protocol_head"] == PROTOCOL and
            seal["actual_trajectories"] == seal["actual_predictions"] == 48 and seal["fresh_target_calls"] == seal["new_fit"] == seal["new_scoring"] == 0 and not seal["blocked_teacher_calls"], "preregistered blind outputs")
    seeds = [int.from_bytes(hashlib.sha256(("hepta-20261209-block-head-fresh-suffix-v2|" + str(k)).encode()).digest()[:8],"little") for k in range(6)]
    require(seal["actual_source_calls"] == [[s,4] for s in seeds], "fixed seeds")
    require(sorted(seal["fixed_donors"]) == list(map(str,MODELS)) and len(seal["public_inputs"]) == 6 and len(seal["paired_actual_endpoints"]) == 24, "32 files")
    heads, events, pairs = {}, {}, {}
    for m in MODELS:
        heads[m] = verified_npz(seal["fixed_donors"][str(m)], f"sealed/donor-{m}.npz", ("W","Wt","Q","S","U","theta","block_delta"))
        h = heads[m]
        require(float(h["theta"]) == 5e-5 and all((h[k] > 0).all() for k in ("Q","S","U")), "actual frozen theta and scales")
        D = h["block_delta"]
        for key,name in (("W","W"), ("Wt","Wt"), ("block_delta","D")):
            require(sha(h[key].tobytes()) == PINNED_HEAD[m][name], "original fitted weight words")
        reconstructed = np.empty_like(h["W"])
        for j in range(4):
            require(all(D[i,j] == 0 for i in range(4) if i//2 != j//2),"block-sparse within-family update")
            reconstructed[:,j] = h["W"][:,j]*(1+D[j,j]) + h["W"][:,j^1]*D[j^1,j]
        require(same(h["Wt"],reconstructed), "exact frozen intra-family readout reconstruction")
    for k, item in enumerate(seal["public_inputs"]):
        require((item["k"], item["seed"]) == (k,seeds[k]), "original input key")
        events[k] = verified_npz(item["file"], f"sealed/public-input-k{k}.npz", ("public_input",))["public_input"]
        require(sha(events[k][:,:40].tobytes()) == "a29f2d4cfd4c89e44c4a530b17ac3500827eaa303d17c8e307c763ef99b503d5", "unchanged prefix words")
    for item in seal["paired_actual_endpoints"]:
        k,m,l = item["k"],item["model"],item["label"]
        require(k in events and m in heads and l in ("center","plus_half") and item["seed"] == seeds[k] and
                item["theta_le"] == struct.pack("<d", 0.0 if l == "center" else 5e-5).hex() and (k,m,l) not in pairs and len(item["actual_trajectory_sources"]) == 2, "endpoint coordinates")
        pairs[k,m,l] = verified_npz(item["file"], f"sealed/k{k}-model{m}-{l}.npz", ("paired_full_feature","normalized_W","normalized_Wt","prediction_W","prediction_Wt"))
    require(len(pairs) == 24 and diagnostics["verified_npz_files"] == 32, "complete forecast roster before labels")
    record("FORECASTS-VERIFIED-BEFORE-LABELS.json", {"pins": pin, "forecast_files": 32, "field_count": diagnostics["verified_npz_fields"], "fresh_labels": 0})
    model, teacher = source_functions()
    ledger.update(model["empty_head_cost"]())
    targets = {}
    diagnostics["stage"] = "external fixed teacher on six sealed inputs"
    for k in range(6):
        views = {}
        for steps in (10,20):
            diagnostics["external_teacher_calls"] += 1
            y = teacher["targets"](events[k],[j*.025 for j in range(41,105)],steps)
            d = np.concatenate([y[name] for name in teacher["FAMILIES"]],axis=-1)
            require(d.shape == (64,4,4) and np.isfinite(d).all(),"teacher outputs")
            views[steps] = d
        err = float(np.max(abs(views[10]-views[20])))
        artifact = evidence_npz(f"targets-k{k}.npz",{"target10":views[10],"target20":views[20]})
        diagnostics["teacher_rows"].append({"k":k, "seed":seeds[k], "max_10_20":err, "archive":artifact})
        targets[k] = views[10]
    require(all(row["max_10_20"] <= 1e-8 for row in diagnostics["teacher_rows"]), "external target agreement for all suffixes")
    for k in range(6):
        for m in MODELS:
            h = heads[m]
            metrics, originals = {}, {}
            for name,label,weights in ARMS:
                diagnostics["stage"] = [k,m,name]
                d, capture = pairs[k,m,label], {}
                metrics[name] = model["evaluate"](d["paired_full_feature"], targets[k], {"scale":h["S"],"weights":h[weights],"units":h["U"]}, h["Q"], capture, ledger)
                require(same(capture["normalized_prediction"],d["normalized_"+weights]) and same(capture["prediction"],d["prediction_"+weights]), "actual scoring uses exactly the sealed forecasts")
                diagnostics["checked_predictions"] += 1
                originals.update({name+"__"+key:arr for key,arr in capture.items()})
            info = evidence_npz(f"scores-k{k}-model{m}.npz", originals)
            contrasts = {name:comparison(metrics[name],metrics["baseline"]) for name in ("joint","state_only","head_only")}
            interaction = six(metrics["joint"])-six(metrics["state_only"])-six(metrics["head_only"])+six(metrics["baseline"])
            row = {"k":k, "model":m, "seed":seeds[k], "metrics":metrics, "versus_baseline":contrasts, "interaction_joint_minus_state_minus_head_plus_baseline":interaction.tolist(),"original_arrays":info}
            record(f"row-k{k}-model{m}.json", row)
            diagnostics["scored"].append(row)
    require(ledger["evaluations"] == ledger["predict_matmuls"] == diagnostics["checked_predictions"] == 48 and
            ledger["evaluation_target_positions"] == 98304 and ledger["fit_attempts"] == 0, "complete original ledger")
    outcomes = {arm:[all(r["versus_baseline"][arm]["mixed_pass"] for r in diagnostics["scored"] if r["k"] == k) for k in range(6)] for arm in ("joint","state_only","head_only")}
    clock.update(wall_before_result_ns=time.perf_counter_ns()-T, cpu_before_result_ns=time.process_time_ns()-CPU, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result = {"primary_status":"PASS_6_OF_6" if all(outcomes["joint"]) else "HELD_OUT_TRANSFER_GATE_FAILED", "outcomes_by_suffix":outcomes,
              "success_counts":{k:sum(v) for k,v in outcomes.items()}, "protocol_commit":PROTOCOL, "fixed_donors":MODELS,
              "fields":FIELDS, "pins":pin,"prior_blind_execution_wall_ns":receipt["wrapper_wall_ns_before_receipt"],
              "logical_per_arm":{"suffix_model_repetitions":12,"objective_calls":12,"paired_mesh_trajectories_needed":24},
              "whole_physical":{"blind_trajectories":48,"blind_prediction_matmuls":48,"new_original_evaluations":48,"external_teacher_calls":12,"new_fit":0},
              "donor_selection":"Two original v1 positive-theta models. Within-family readout matrices jointly fitted on two historical TRAIN materials. Original result f9bb11feb060470aad9a8c1b0a427712f636b5b5d2012606986b1fb7f486e679. Fixed before v2 public suffixes.", "cost":clock,
              "head_cost":ledger, "readback":diagnostics,"adoption":False,"agent_task_observations":0}
    ident = record("RESULT.json",result)
    print(json.dumps({"status":result["primary_status"],"counts":result["success_counts"],"result":ident,"cost":clock}),flush=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException as err:
        record("FAILURE.json", {"error":repr(err),"traceback":traceback.format_exc(),"ledger":ledger,"diagnostics":diagnostics,
                                 "wall_ns":time.perf_counter_ns()-T,"cpu_ns":time.process_time_ns()-CPU})
        raise
