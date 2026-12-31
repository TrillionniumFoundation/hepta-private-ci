"""One create-only fit/selection on an authorized actual HCSN PenDigits bank.

No network access, external test reads, Torch, live model adoption or overwrites.
All branches and failed attempts remain in the result.  Execute only with the
exact reviewed protocol hash.  The owner must separately review final replay.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import numpy as np
import scipy
from scipy.linalg import expm
import weight_edit_core as core


def pin(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked(record):
    path = Path(record["path"])
    core.require(path.is_absolute() and path.is_file() and not path.is_symlink(), "absolute regular pinned input")
    raw = path.read_bytes()
    core.require({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                 == {k: record[k] for k in ("bytes", "sha256")}, "input identity: " + path.name)
    return raw


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def put(root, name, raw):
    path = root / name
    core.require(path.parent == root and not path.exists(), "create-only flat output")
    with path.open("xb") as f:
        f.write(raw)
    return {"file": name, **pin(path)}


def qsummary(q):
    return {k: v for k, v in q.items() if k not in ("terminal_log_score", "predictions")}


class Meter:
    def __init__(self, out, result):
        self.result = result
        self.counts = result.setdefault("counts", {})
        self.started, self.cpu = time.monotonic(), time.process_time()
        self.path = out / "OPERATIONS.jsonl"
        self.stream = self.path.open("x", encoding="utf8")
        self.events = 0

    def emit(self, name, data=None):
        self.counts[name] = self.counts.get(name, 0) + 1
        self.events += 1
        row = {"event": self.events, "operation": name, "count": self.counts[name],
               "wall_seconds": time.monotonic()-self.started, "CPU_seconds": time.process_time()-self.cpu,
               "data": data or {}}
        self.stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+"\n")
        self.stream.flush()
        if self.events % 64 == 0 or name.endswith("frozen"):
            os.fsync(self.stream.fileno())

    def readout(self, fn, rows, purpose):
        self.counts["actual_detector_example_attempts"] = self.counts.get("actual_detector_example_attempts",0)+rows
        self.emit("actual_detector_batch_started", {"examples":rows,"purpose":purpose})
        value = fn()
        self.counts["actual_detector_example_completions"] = self.counts.get("actual_detector_example_completions",0)+rows
        self.emit("actual_detector_batch_completed", {"examples":rows,"purpose":purpose})
        return value

    def close(self):
        self.stream.flush(); os.fsync(self.stream.fileno()); self.stream.close()
        self.result["operation_log"] = {"file":self.path.name,**pin(self.path),"events":self.events}


def feature_reference(trace):
    from math import erfc, sqrt
    p = np.asarray(trace, dtype=float)
    lo, hi = p.min(0), p.max(0); span = hi - lo
    pos = (p - (lo + hi) / 2) * 2 / (.7 * span + .3 * max(span))
    a = np.ones(8); b = np.zeros(8); rows = []
    for k in range(8):
        z = np.r_[pos[k], (pos[k] - pos[max(0, k - 1)]) * .75]
        for j, v in enumerate(np.r_[z, -z]):
            h = erfc(max(0., 1 - .75 * v) / sqrt(2))
            matrix = np.array([[-.5-h, 0., .5], [.75*h/4, -.75, .75*.75*h], [0., 0., 0.]])
            a[j], b[j], _ = expm(matrix) @ np.array([a[j], b[j], 1.])
        rows.append(np.r_[z, a * 1.7, b * 1.7])
    return np.concatenate(rows)


def run(protocol, out, result, meter):
    before = {k: {"path": r["path"], **pin(r["path"])} for k, r in protocol["inputs"].items()}
    result["identities_before"] = before
    for r in protocol["inputs"].values():
        checked(r)
    qualification = json.loads(checked(protocol["inputs"]["qualification"]))
    core.require(qualification["status"] == "PASS" and qualification["tests_run"] == 11
                 and qualification["source"]["sha256"] == pin(Path(core.__file__))["sha256"], "same qualified numerical core")
    source = Path(protocol["inputs"]["feature_source"]["path"])
    spec = importlib.util.spec_from_file_location("frozen_pen_v6", source)
    pen = importlib.util.module_from_spec(spec); spec.loader.exec_module(pen)
    meter.emit("actual_checkpoint_load_started")
    with np.load(protocol["inputs"]["checkpoint"]["path"], allow_pickle=False) as z:
        bank = {k: z[k].copy() for k in z.files}
    meter.emit("actual_checkpoint_load_completed")
    original_ids = core.bank_identity(bank)
    core.require(all(np.isfinite(v).all() for v in bank.values()), "all actual checkpoint tensors finite")
    meter.emit("template_regeneration_started", {"examples":430})
    expected = pen.compile_bank()
    meter.emit("template_regeneration_completed", {"examples":430})
    core.require(set(bank) == set(expected) and all(np.allclose(bank[k], expected[k], rtol=1e-12, atol=1e-12)
                 for k in bank), "actual checkpoint matches source-defined deterministic bank")
    result["checkpoint_parameter_identities"] = original_ids
    result["bank_source_regeneration_max_abs"] = max(float(np.max(np.abs(bank[k] - expected[k]))) for k in bank)
    raw = checked(protocol["inputs"]["development"])
    core.require(struct.unpack(">8sIII", raw[:20]) == (b"HCSNI01\0", 1495, 8, 10) and len(raw) == 240715,
                 "exact original development format")
    xy = np.frombuffer(raw, dtype="<f4", offset=20, count=1495*40).reshape(1495, 8, 5)[:, :, :2].astype(np.float64)
    labels = np.frombuffer(raw, dtype=np.uint8, offset=20+1495*160).astype(np.int64)
    core.require(labels.shape == (1495,) and ((labels >= 0) & (labels < 10)).all(), "external labels")
    sorted_rows = sorted(range(1495), key=lambda i: hashlib.sha256((protocol["split_prefix"] + str(i)).encode()).digest())
    train = np.array(sorted_rows[:1000], dtype=np.int64)
    validation = np.array(sorted_rows[1000:], dtype=np.int64)
    core.require(len(set(train) & set(validation)) == 0, "fit and selection disjoint rows")
    started, cpu = time.monotonic(), time.process_time()
    meter.emit("actual_feature_pass_started", {"examples":1495})
    features = pen.features(xy)["mixed"]
    meter.emit("actual_feature_pass_completed", {"examples":1495})
    original_scores = meter.readout(lambda:pen.logits(bank, "mixed", features),1495,"source baseline")
    independent_scores = meter.readout(lambda:core.class_logits(bank, features),1495,"independent baseline readout")
    core.require(np.array_equal(original_scores, independent_scores), "source and independent readout exact parity")
    ref_errors = [float(np.max(np.abs(feature_reference(xy[i]) - features[i]))) for i in (0,101,507,723,940,1277,1494)]
    core.require(max(ref_errors) < 2e-12, "independent matrix exponential state/feature parity")
    baseline = core.quality(original_scores, labels)
    prior = json.loads(checked(protocol["inputs"]["prior_quality"]))["arm"]["mixed"]
    core.require(baseline["correct"] == prior["correct"] == 1226
                 and baseline["confusion"] == prior["confusion_true_by_pred"], "actual original inference reproduces retained result")
    xtrain, mean, scale = core.design(features[train])
    xall = core.design(features, mean, scale)[0]
    s_train, y_train = original_scores[train], labels[train]
    s_val, y_val, xval = original_scores[validation], labels[validation], xall[validation]
    baseline_val = core.quality(s_val, y_val)
    result["preparation"] = {"wall_seconds": time.monotonic()-started, "CPU_seconds": time.process_time()-cpu,
       "features": core.identity(features), "training_design": core.identity(xtrain),
       "normalizer_mean": core.identity(mean), "normalizer_scale": core.identity(scale),
       "matrix_exponential_reference_traces": 7, "reference_max_abs_error": max(ref_errors),
       "source_readout_bitwise_equal": True, "baseline_development": qsummary(baseline),
       "train_rows": train.tolist(), "validation_rows": validation.tolist(),
       "train_row_identity": core.identity(train), "validation_row_identity": core.identity(validation),
       "newly_pristine_data": False, "parent_historically_saw_development_feedback": True}
    meter.emit("full_training_gram_started",{"rows":1000,"columns":161})
    gram = xtrain.T @ xtrain / len(xtrain)
    meter.emit("full_training_gram_completed",{"rows":1000,"columns":161})
    indices = np.r_[np.arange(64), 160]
    fixture_x = xtrain[:, indices]
    fixture_g = fixture_x.T @ fixture_x / len(fixture_x) + .0625*np.eye(65)
    residual = core.smoothed_target(y_train) - (s_train - s_train.mean(axis=1, keepdims=True))
    fixture_rhs = fixture_x.T @ residual[:, :4] / len(fixture_x)
    meter.emit("native_fixture_reference_solve_started",{"dimension":65,"rhs":4})
    fixture_solution = np.linalg.solve(fixture_g, fixture_rhs)
    meter.emit("native_fixture_reference_solve_completed",{"dimension":65,"rhs":4})
    fixture_records = {name: put(out, name+".f64le", np.asarray(v, dtype="<f8").tobytes())
                       for name,v in (("fixture_A65",fixture_g),("fixture_B65x4",fixture_rhs),
                                      ("fixture_X65x4_reference",fixture_solution),
                                      ("fixture_design_X1000x65",fixture_x),
                                      ("fixture_target_T1000x4",residual[:,:4]))}
    result["native_fixture"] = {"dimension": 65, "right_hand_sides": 4, "feature_columns": indices.tolist(),
       "actual_checkpoint": protocol["inputs"]["checkpoint"]["sha256"], "lambda": .0625,
       "basis": "TRAIN standardized mixed feature columns 0..63 and affine constant column 160",
       "purpose": "actual bounded numerical subproblem; not full 161-dimensional candidate planner parity",
       "arithmetic": "NumPy FP64 GEMM accumulation; G=X.T@X/1000 + binary64(1/16)*I; B=X.T@R/1000",
       "exact_symmetric_bytes": bool(np.array_equal(fixture_g, fixture_g.T)),
       "minimum_measured_eigenvalue": float(np.linalg.eigvalsh(fixture_g)[0]),
       "files": fixture_records}
    fit_rows = {}; candidates = {}; selected = {}
    result["fit_rows"] = fit_rows; result["selection"] = selected
    for family in ("direct", "CE", "NDU"):
        t0, c0 = time.monotonic(), time.process_time(); fit_rows[family] = []
        for lam in core.LAMBDAS:
            name = family + ".lambda_" + str(core.LAMBDAS.index(lam))
            row = {"lambda":lam,"status":"STARTED_NOT_COMPLETED"}
            fit_rows[family].append(row)
            meter.emit("candidate_fit_started", {"family":family,"lambda":lam})
            def observe(operation, fields):
                meter.emit(operation, {"family":family,"lambda":lam,**fields})
            if family == "direct":
                theta, diagnostics = core.direct_fit(xtrain, s_train, y_train, lam, gram, observe)
            else:
                theta, diagnostics = core.gradient_fit(xtrain, s_train, y_train, lam, family, observe)
            meter.emit("candidate_fit_completed", {"family":family,"lambda":lam})
            candidate = core.absorb(bank, theta, mean, scale)
            actual_scores = meter.readout(lambda:pen.logits(candidate,"mixed",features),1495,"preselection materialized "+name)
            algebraic = original_scores + xall @ theta
            defect = float(np.max(np.abs(actual_scores-algebraic)))
            core.require(defect < 1e-10,"preselection materialization error bound")
            row.update(theta=core.identity(theta), diagnostics=diagnostics,
                       train=core.quality(actual_scores[train],y_train),
                       validation=core.quality(actual_scores[validation],y_val),
                       actual_materialized_parameter_identities=core.bank_identity(candidate),
                       materialization_max_abs_logit_error=defect,
                       algebraic_vs_materialized_argmax_differences=int((actual_scores.argmax(1)!=algebraic.argmax(1)).sum()))
            row["parameter_payload"] = put(out, name+".theta.f64le", theta.astype("<f8").tobytes())
            row["status"]="COMPLETED_MATERIALIZED_BEFORE_SELECTION"
            row["retained_record"]=put(out,name+".result.json",encode(row))
            meter.emit("candidate_evidence_frozen", {"family":family,"lambda":lam,"record":row["retained_record"]})
            candidates[name] = theta.copy()
        chosen = core.choose_validation(fit_rows[family], baseline_val)
        selected[family] = {"fallback_to_parent": chosen is None,
                            "lambda": None if chosen is None else chosen["lambda"]}
        candidates[family] = (np.zeros((161,10),dtype=np.float64) if chosen is None else
                             candidates[family + ".lambda_" + str(core.LAMBDAS.index(chosen["lambda"]))].copy())
        selected[family].update(wall_seconds=time.monotonic()-t0, CPU_seconds=time.process_time()-c0)
    permutation = np.random.default_rng(protocol["permutation_seed"]).permutation(1000)
    lam = selected["direct"]["lambda"] if selected["direct"]["lambda"] is not None else core.LAMBDAS[-1]
    meter.emit("permuted_fit_started",{"lambda":lam})
    candidates["permuted"], perm_diagnostics = core.direct_fit(xtrain,s_train,y_train[permutation],lam,gram,
                             lambda operation,fields:meter.emit(operation,{"family":"permuted","lambda":lam,**fields}))
    meter.emit("permuted_fit_completed",{"lambda":lam})
    selected["permuted"] = {"lambda": lam, "not_selected_by_validation": True, "diagnostics": perm_diagnostics,
                             "permutation": core.identity(permutation)}
    # All resulting modifications are materialized inside the original two
    # tensors. No learned host normalization or new inference branch remains.
    evaluated = {}; manifests = []
    result["selected_materialized"] = evaluated; result["selected_candidate_records"] = manifests
    for method in ("direct", "CE", "NDU", "permuted", "zero", "constant"):
        if method in candidates:
            candidate = ({k:v.copy() for k,v in bank.items()} if not np.count_nonzero(candidates[method])
                         else core.absorb(bank, candidates[method], mean, scale))
            algebraic = original_scores + xall @ candidates[method]
        else:
            candidate = {k:v.copy() for k,v in bank.items()}
            candidate["mixed_W"][:] = 0.
            priors = (np.bincount(y_train, minlength=10)+1)/(len(y_train)+10)
            candidate["mixed_b"][:] = 0. if method == "zero" else np.log(priors)[candidate["labels"]]
            algebraic = np.zeros_like(original_scores) if method == "zero" else np.tile(np.log(priors),(len(labels),1))
        expected_ids = core.bank_identity(candidate)
        original_saved = {k:bank[k].copy() for k in ("mixed_W","mixed_b")}
        try:
            meter.emit("selected_install_started",{"method":method})
            for k in original_saved:
                bank[k][:] = candidate[k]
            core.require(core.bank_identity(bank) == expected_ids, "actual full bank installation")
            meter.emit("selected_install_completed",{"method":method})
            actual = meter.readout(lambda:pen.logits(bank,"mixed",features),1495,"selected "+method)
            defect = float(np.max(np.abs(actual-algebraic)))
            core.require(defect < 1e-10, "materialized checkpoint vs affine plan")
            evaluated[method] = {"train":core.quality(actual[train],y_train),
                                 "validation":core.quality(actual[validation],y_val),
                                 "materialization_max_abs_logit_error":defect}
            if method in ("direct","CE","NDU") and not selected[method]["fallback_to_parent"]:
                chosen=next(r for r in fit_rows[method] if r["lambda"]==selected[method]["lambda"])
                core.require(evaluated[method]["validation"]["predictions_identity"]==chosen["validation"]["predictions_identity"]
                             and evaluated[method]["validation"]["terminal_identity"]==chosen["validation"]["terminal_identity"],
                             "selected actual validation is exactly the preselection actual validation")
                core.require(evaluated[method]["validation"]["correct"]>=baseline_val["correct"]
                             and evaluated[method]["validation"]["terminal_NDU"]-baseline_val["terminal_NDU"]>=core.MIN_NDU_GAIN,
                             "actual selected quality gate with declared margin")
            path=out/(method+".candidate.npz")
            core.require(not path.exists(), "new isolated candidate")
            with path.open("xb") as f:
                np.savez_compressed(f,**bank)
            generation=hashlib.sha256(encode({"parent":protocol["inputs"]["checkpoint"]["sha256"],
                          "method":method,"parameters":expected_ids})).hexdigest()
            manifests.append({"method":method,"file":path.name,**pin(path),"generation":generation,
                              "all_parameter_identities":expected_ids})
        finally:
            meter.emit("selected_restore_started",{"method":method})
            for k in original_saved:
                bank[k][:]=original_saved[k]
        core.require(core.bank_identity(bank)==original_ids,"all original parameters restored")
        restored=meter.readout(lambda:pen.logits(bank,"mixed",features),1495,"restore "+method)
        core.require(np.array_equal(restored,original_scores),"all 1495 original logits bitwise restored")
        meter.emit("selected_restore_completed",{"method":method,"original_logits":core.identity(restored)})
        put(out,method+".selected.json",encode({"quality":evaluated[method],"candidate":manifests[-1],"complete_restore_pass":True}))
        meter.emit("selected_candidate_frozen",{"method":method,"candidate":manifests[-1]})
    c=meter.counts
    core.require(c["actual_checkpoint_load_completed"]==1 and c["candidate_fit_completed"]==12
                 and c["gradient_objective_completed"]==1032 and c["Adam_update_completed"]==1024
                 and c["selected_install_completed"]==c["selected_restore_completed"]==6
                 and c["actual_detector_batch_completed"]==26
                 and c["actual_detector_example_completions"]==38870,"actual complete measured counts")
    result["fixed_nonexecution_counts"]={"original_file_writes":0,"test_reads":0,"test_evaluations":0,"backbone_gradient_steps":0}
    result["candidate_manifest"] = put(out,"CANDIDATES.frozen.json",encode({
        "schema":"hepta.wsp.pen-v6.candidates.v1","parent":protocol["inputs"]["checkpoint"],
        "fit_protocol_sha256":result["protocol_sha256"],"selection":selected,"candidates":manifests,
        "test_data_unopened_by_this_run":True,"test_historically_exposed_to_project":True,
        "production_adoption":False}))
    after={k:{"path":r["path"],**pin(r["path"])} for k,r in protocol["inputs"].items()}
    core.require(before==after,"all input files unchanged")
    result["identities_after"]=after
    result["all_parent_and_input_bytes_unchanged"]=True


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--protocol",required=True);parser.add_argument("--sha256",required=True)
    args=parser.parse_args();raw=Path(args.protocol).read_bytes()
    core.require(hashlib.sha256(raw).hexdigest()==args.sha256,"reviewed protocol")
    protocol=json.loads(raw);here=Path(__file__).resolve().parent
    for name,entry in protocol["sources"].items():
        core.require(pin(here/name)==entry,"reviewed complete source: "+name)
    core.require(protocol["schema"]=="hepta.wsp.pen-v6.fit-protocol.v1", "fixed protocol")
    core.require(all(os.environ.get(n)=="1" for n in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")),"bounded single-thread BLAS")
    out=Path(protocol["output"]);out.mkdir(exist_ok=False)
    start,cpu=time.monotonic(),time.process_time()
    result={"schema":"hepta.wsp.pen-v6.fit-result.v1","status":"FAILED_OR_PARTIAL",
      "protocol_sha256":args.sha256,"execution_completed":False,"scope":"actual authorized PenDigits HCSN bank; not Pocket4 or speech CURRENT",
      "runtime":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,"executable":sys.executable},
      "real_checkpoint_execution":True,"production_eligible":False,"autonomous_unknown_circuit_discovery_claimed":False}
    def timeout(_a,_b):
        raise TimeoutError("fixed 300-second local fit budget")
    signal.signal(signal.SIGALRM,timeout);signal.alarm(300)
    meter=Meter(out,result)
    try:
        run(protocol,out,result,meter)
        result["status"]="COMPLETED_ACTUAL_CHECKPOINT_FIT_AND_FROZEN_SELECTION";result["execution_completed"]=True
    except BaseException as error:
        result["error"]={"type":type(error).__name__,"message":str(error)}
    finally:
        signal.alarm(0)
        meter.close()
        result.update(wall_seconds=time.monotonic()-start,CPU_seconds=time.process_time()-cpu,
                      peak_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
        put(out,"RESULT.private.json",encode(result))
    print(json.dumps({"status":result["status"],"output":str(out),"CPU_seconds":result["CPU_seconds"],"wall_seconds":result["wall_seconds"]}))
    return 0 if result["execution_completed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
