"""Finite TRAIN/VAL-only analytic targets; test is a separate frozen replay."""
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import signal
import struct
import sys
import time

ROOT = Path(__file__).resolve().parent
LAMBDAS = [2.0**-12, 2.0**-8, 2.0**-4, 1.0]
FAMILIES = ["margin_projection", "balanced_margin_projection"]
GAP = math.log(0.9) - math.log(0.1 / 9.0)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def pin(path):
    raw = Path(path).read_bytes()
    return {"path": str(Path(path).resolve()), "bytes": len(raw), "sha256": sha(raw)}


def checked(record):
    raw = Path(record["path"]).read_bytes()
    if len(raw) != record["bytes"] or sha(raw) != record["sha256"]:
        raise ValueError("frozen identity changed")
    return raw


def module(name, record):
    checked(record)
    spec = importlib.util.spec_from_file_location(name, record["path"])
    result = importlib.util.module_from_spec(spec); spec.loader.exec_module(result)
    return result


def prepare(inputs, native, packed, compiler):
    paths = {"driver": Path(__file__).resolve(), "method": ROOT / "METHOD_ZH.md",
             "parent": inputs / "pen_original/real/pen_heads.npz",
             "development": inputs / "development_inputs.bin", "pen": inputs / "pen_original/real/pen.py",
             "core": inputs / "pen_experiment/weight_edit_core.py",
             "old_protocol": inputs / "pen_experiment/FIT_PROTOCOL.private.json",
             "old_fit": inputs / "pen_experiment/fit_v1/RESULT.private.json",
             "old_candidates": inputs / "pen_experiment/fit_v1/CANDIDATES.frozen.json",
             "wrapper": native / "native_chunks.py", "runtime_guard": native / "runtime_identity.py",
             "runtime_manifest": native / "RUNTIME_DEPENDENCIES.v2.json",
             "hia_copy": native / "wsp_f64_replace_chunk_v1.hepta",
             "copy_elf": native / "build_v1/wsp_f64_replace_chunk_v1.so",
             "packed_contract": packed / "NUMERICAL_CONTRACT_ZH.md",
             "packed_source": packed / "ridge_q28_packed161.hepta",
             "packed_elf": packed / "build_v1/ridge_q28_packed161.so",
             "packed_build": packed / "build_v1/BUILD_RESULT.json",
             "packed_receipt": packed / "build_v1/build_receipt.json",
             "packed_reference": packed / "dense_reference.py"}
    for method in ["direct", "CE", "NDU"]:
        paths["old_" + method] = inputs / ("pen_experiment/fit_v1/" + method + ".candidate.npz")
        paths["old_" + method + "_theta"] = inputs / ("pen_experiment/fit_v1/" + method + ".lambda_0.theta.f64le")
    manifest = json.loads(paths["runtime_manifest"].read_bytes())
    for row in manifest["modules"]:
        paths[row["module"]] = compiler / row["relative_path"]
        if pin(paths[row["module"]])["sha256"] != row["sha256"]:
            raise ValueError("runtime binding differs")
    old = json.loads(paths["old_protocol"].read_bytes())
    if old["budgets"]["lambda_grid"] != LAMBDAS:
        raise ValueError("prior lambda grid differs")
    protocol = {"schema": "hepta.wsp.analytic-margin-projection.r1", "inputs": {k: pin(p) for k, p in paths.items()},
                "compiler_root": str(compiler), "families": FAMILIES, "lambdas": LAMBDAS,
                "training_rows": 1000, "validation_rows": 495, "support": [161, 10],
                "split_prefix": old["split_prefix"], "normalization": "unchanged original TRAIN mean/std",
                "target_gap": GAP, "target_gap_basis": "original true probability 0.9 versus each wrong probability 0.1/9",
                "balanced_weight": "1000/(10*TRAIN_class_count); no validation or test counts",
                "selection": old["budgets"]["validation_selection"],
                "fit_candidates_per_family": 4, "fit_gradient_calls": 0,
                "fit_dense_MAC_cap_per_family": 2000000000,
                "fit_dense_MAC_conservative_charge_per_family": 1000*161*161 + 1000*161*10 + 4*(3*161**3 + 2*161*161*10),
                "materialization_native_calls": 80, "development_full_forwards": 9,
                "fit_wall_seconds": 300, "threads": 1, "parameter_norm_hard_cap": None,
                "norm_note": "Original protocol has ridge penalties and work cap, no hard parameter-radius constraint.",
                "old_test": old["final_test_contract"], "test_file": str(inputs / "pendigits.tes"),
                "fit_test_reads": 0, "old_test_historically_exposed": True,
                "native_planner": "one separately frozen 161x10 attempt for selected unweighted family; six <=64KiB views; fixed original Q28/pivot/tolerance; no adaptive retry",
                "production_changes": 0}
    save(ROOT / "FIT_PROTOCOL.private.json", protocol)
    print(json.dumps({"status": "FROZEN", "protocol_sha256": sha((ROOT / "FIT_PROTOCOL.private.json").read_bytes())}))


def project_targets(scores, labels, np):
    target = scores.copy()
    active_counts = []
    for i, label in enumerate(labels):
        wrong = [j for j in range(10) if j != label]
        ordered = sorted(wrong, key=lambda j: (-scores[i, j], j))
        total, count, level = float(scores[i, label]), 1, float(scores[i, label])
        for j in ordered:
            point = float(scores[i, j]) + GAP
            if point <= level:
                break
            total += point; count += 1; level = total / count
        target[i, label] = level
        for j in wrong:
            target[i, j] = min(float(scores[i, j]), level - GAP)
        active_counts.append(count - 1)
    delta = target - scores
    row = np.arange(len(labels))
    dual = np.maximum(scores - target, 0.0); dual[row, labels] = 0.0
    slack = target[row, labels, None] - target - GAP
    slack[row, labels] = 0.0
    kkt = {"minimum_wrong_margin_slack": float(slack.min()),
           "maximum_dual_stationarity_error": float(np.max(np.abs(delta[row, labels] - dual.sum(1)))),
           "maximum_complementarity_error": float(np.max(np.abs(dual * slack))),
           "maximum_row_sum": float(np.max(np.abs(delta.sum(1)))),
           "already_margin_feasible_rows": int(sum(v == 0 for v in active_counts))}
    if kkt["minimum_wrong_margin_slack"] < -1e-10 or max(kkt[k] for k in
            ["maximum_dual_stationarity_error", "maximum_complementarity_error", "maximum_row_sum"]) > 1e-10:
        raise ValueError("analytic logit projection KKT check failed")
    return delta, kkt


def environment():
    if not all(os.environ.get(k) == "1" for k in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]):
        raise ValueError("single-thread environment required")


def fit(expected):
    environment()
    import numpy as np
    protocol_raw = (ROOT / "FIT_PROTOCOL.private.json").read_bytes()
    if sha(protocol_raw) != expected:
        raise ValueError("fit protocol mismatch")
    protocol = json.loads(protocol_raw); inputs = protocol["inputs"]
    for record in inputs.values():
        checked(record)
    core, pen = module("projection_core_r1", inputs["core"]), module("projection_pen_r1", inputs["pen"])
    sys.path.insert(0, str(Path(inputs["wrapper"]["path"]).parent))
    from native_chunks import NativeF64Chunks
    out = ROOT / "fit_r1"; out.mkdir(exist_ok=False)
    log = (out / "OPERATIONS.private.jsonl").open("x")
    started, cpu = time.monotonic(), time.process_time()
    native = None
    result = {"schema": "hepta.wsp.analytic-projection-fit-result.r1", "status": "FAILED_OR_PARTIAL",
              "protocol_sha256": expected, "families": {}, "selection": {},
              "fits_completed": 0, "gradient_calls": 0, "test_reads": 0,
              "native_calls": 0, "full_forward_batches": 0, "production_changes": 0}

    def event(kind, **fields):
        log.write(json.dumps({"event": kind, **fields}, sort_keys=True, allow_nan=False) + "\n")
        log.flush(); os.fsync(log.fileno())

    def load(path):
        with np.load(path, allow_pickle=False) as z:
            return {k: z[k].copy() for k in z.files}

    def compact(q):
        return {k: q[k] for k in ["samples", "correct", "accuracy", "macro_recall", "mean_CE", "mean_Brier", "terminal_NDU"]}

    def timeout(signum, frame):
        raise TimeoutError("fixed 300-second fit budget exhausted")

    signal.signal(signal.SIGALRM, timeout); signal.alarm(300)
    try:
        parent = load(inputs["parent"]["path"]); parent_ids = core.bank_identity(parent)
        raw = checked(inputs["development"])
        if struct.unpack(">8sIII", raw[:20]) != (b"HCSNI01\0", 1495, 8, 10) or len(raw) != 240715:
            raise ValueError("original development format differs")
        xy = np.frombuffer(raw, dtype="<f4", offset=20, count=1495*40).reshape(1495, 8, 5)[:, :, :2].astype(np.float64)
        labels = np.frombuffer(raw, dtype=np.uint8, offset=20+1495*160).astype(np.int64)
        order = sorted(range(1495), key=lambda i: hashlib.sha256((protocol["split_prefix"] + str(i)).encode()).digest())
        train, val = np.asarray(order[:1000]), np.asarray(order[1000:])
        features = pen.features(xy)["mixed"]
        baseline = pen.logits(parent, "mixed", features); result["full_forward_batches"] += 1
        x, mean, scale = core.design(features[train]); xall = core.design(features, mean, scale)[0]
        prior = json.loads(checked(inputs["old_fit"]))["preparation"]
        for value, key in [(features, "features"), (x, "training_design"), (mean, "normalizer_mean"),
                           (scale, "normalizer_scale"), (train, "train_row_identity"), (val, "validation_row_identity")]:
            if core.identity(value) != prior[key]:
                raise ValueError("original data split or feature normalization differs")
        y = labels[train]; residual, projection_kkt = project_targets(baseline[train], y, np)
        fixed = core.smoothed_target(y) - (baseline[train] - baseline[train].mean(1, keepdims=True))
        baseline_val = core.quality(baseline[val], labels[val])
        counts = np.bincount(y, minlength=10)
        if np.any(counts == 0):
            raise ValueError("class-balanced objective needs all training classes")
        result["baseline"] = {"train": compact(core.quality(baseline[train], y)), "validation": compact(baseline_val)}
        result["diagnostics"] = {"projection_kkt": projection_kkt,
             "fixed_target_mean_squared_increment": float(np.mean(np.sum(fixed*fixed, 1))),
             "projected_target_mean_squared_increment": float(np.mean(np.sum(residual*residual, 1))),
             "original_direct_backward_error": 1.900467463675945e-17,
             "training_class_counts": counts.tolist(), "feature_generator_changed": False,
             "prior_grid_repeated": False, "new_target_families": 2}
        for name, array in [("TRAIN_design", x), ("TRAIN_projection_residual", residual),
                            ("normalizer_mean", mean), ("normalizer_scale", scale)]:
            save(out / (name + ".private.f64le"), np.asarray(array, dtype="<f8").tobytes())
        saved = {}
        with NativeF64Chunks(compiler_root=protocol["compiler_root"]) as native:
            result["runtime_identity"] = native.runtime_identity
            for family in FAMILIES:
                family_wall, family_cpu = time.monotonic(), time.process_time()
                rows = []; result["families"][family] = {"rows": rows}
                weights = np.ones(len(x)) if family == FAMILIES[0] else len(x)/(10.0*counts[y])
                z = x * np.sqrt(weights)[:, None]; target = residual * np.sqrt(weights)[:, None]
                gram, rhs = z.T @ z / len(x), z.T @ target / len(x)
                for index, lam in enumerate(LAMBDAS):
                    name = family + ".lambda_" + str(index)
                    event("fit_started", family=family, regularization=lam)
                    a = gram + lam*np.eye(161)
                    lower = np.linalg.cholesky(a)
                    theta = np.linalg.solve(lower.T, np.linalg.solve(lower, rhs))
                    defect = a@theta-rhs
                    denominator = np.linalg.norm(a, np.inf)*np.linalg.norm(theta, np.inf)+np.linalg.norm(rhs, np.inf)
                    backward = float(np.linalg.norm(defect, np.inf)/max(denominator, np.finfo(float).tiny))
                    if not np.isfinite(theta).all() or backward > 1e-12:
                        raise ValueError("analytic ridge residual gate failed")
                    result["fits_completed"] += 1
                    event("fit_completed", family=family, regularization=lam, backward_error=backward)
                    planned = core.absorb(parent, theta, mean, scale)
                    actual = {k: v.copy() for k, v in parent.items()}
                    begin_calls = len(native.receipts)
                    for key in ["mixed_W", "mixed_b"]:
                        old, proposed = parent[key].tobytes(), planned[key].tobytes()
                        event("native_tensor_started", candidate=name, tensor=key)
                        written = native.replace_tensor(old, old, proposed)
                        actual[key] = np.frombuffer(written, dtype="<f8").reshape(parent[key].shape).copy()
                        event("native_tensor_completed", candidate=name, tensor=key)
                    if len(native.receipts)-begin_calls != 10:
                        raise ValueError("whole candidate native call count differs")
                    expected_ids = core.bank_identity(planned)
                    path = out / (name + ".candidate.private.npz")
                    with path.open("xb") as stream:
                        np.savez_compressed(stream, **actual); stream.flush(); os.fsync(stream.fileno())
                    reloaded = load(path)
                    if core.bank_identity(reloaded) != expected_ids:
                        raise ValueError("native complete artifact readback differs")
                    if any(core.identity(reloaded[k]) != v for k, v in parent_ids.items() if k not in ["mixed_W", "mixed_b"]):
                        raise ValueError("unselected tensor changed")
                    scores = pen.logits(reloaded, "mixed", features); result["full_forward_batches"] += 1
                    parity = float(np.max(np.abs(scores-(baseline+xall@theta))))
                    if parity > 1e-10:
                        raise ValueError("materialized vs affine logits differ")
                    train_q, val_q = core.quality(scores[train], y), core.quality(scores[val], labels[val])
                    record = {"family": family, "lambda": lam, "backward_error": backward,
                              "theta_norm_F": float(np.linalg.norm(theta)),
                              "expanded_increment_norm_F": float(np.sqrt(np.sum((actual["mixed_W"]-parent["mixed_W"])**2)
                                                                    + np.sum((actual["mixed_b"]-parent["mixed_b"])**2))),
                              "train": compact(train_q), "validation": compact(val_q),
                              "candidate": pin(path), "tensor_identity": expected_ids,
                              "native_calls": 10, "materialization_max_abs_logit_error": parity,
                              "other_11_tensors_unchanged": True}
                    rows.append(record)
                    save(out / (name + ".theta.private.f64le"), theta.astype("<f8").tobytes())
                    save(out / (name + ".quality.private.json"), {"train": train_q, "validation": val_q})
                    save(out / (name + ".normal.private.npz"), _npz_bytes(np, A=a, B=rhs, theta=theta))
                    save(out / (name + ".result.private.json"), record)
                    saved[(family, lam)] = record
                    event("candidate_frozen", family=family, regularization=lam, candidate_sha256=record["candidate"]["sha256"])
                chosen = core.choose_validation(rows, baseline_val)
                selected = {"fallback_to_parent": chosen is None, "lambda": None if chosen is None else chosen["lambda"],
                            "candidate": inputs["parent"] if chosen is None else chosen["candidate"],
                            "validation": compact(baseline_val) if chosen is None else chosen["validation"]}
                if chosen is not None:
                    index = LAMBDAS.index(chosen["lambda"])
                    selected["normal_system"] = pin(out / (family + ".lambda_" + str(index) + ".normal.private.npz"))
                result["selection"][family] = selected
                result["families"][family].update(wall_seconds=time.monotonic()-family_wall,
                    cpu_seconds=time.process_time()-family_cpu, fits=4,
                    dense_MAC_conservative_charge=protocol["fit_dense_MAC_conservative_charge_per_family"],
                    dense_MAC_cap=2000000000, hard_parameter_radius=None)
            result["native_receipts"] = native.receipts; result["native_calls"] = len(native.receipts)
        for record in inputs.values():
            checked(record)
        if (result["fits_completed"], result["native_calls"], result["full_forward_batches"]) != (8, 80, 9):
            raise ValueError("fixed execution count differs")
        frozen = {"schema": "hepta.wsp.analytic-selection.r1", "fit_protocol_sha256": expected,
                  "families": result["selection"], "test_reads": 0, "test_historically_exposed": True,
                  "test_may_not_reselect": True, "production_adoption": False}
        save(out / "FROZEN_SELECTION.private.json", frozen)
        result.update(status="COMPLETED_FROZEN_TRAIN_VAL_SELECTION", inputs_unchanged=True,
                      selection_manifest_sha256=sha((out/"FROZEN_SELECTION.private.json").read_bytes()))
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
        if native is not None:
            result["native_receipts"] = native.receipts; result["native_calls"] = len(native.receipts)
        raise
    finally:
        signal.alarm(0); log.close()
        result.update(wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu)
        save(out / "RESULT.private.json", result)
        print(json.dumps({k:v for k,v in result.items() if k not in ["native_receipts","runtime_identity","families"]}, sort_keys=True))


def _npz_bytes(np, **arrays):
    buffer = io.BytesIO(); np.savez_compressed(buffer, **arrays)
    return buffer.getvalue()


def evaluate(selection_sha):
    environment()
    import numpy as np
    protocol = json.loads((ROOT/"FIT_PROTOCOL.private.json").read_bytes()); inputs = protocol["inputs"]
    selection_raw = (ROOT/"fit_r1/FROZEN_SELECTION.private.json").read_bytes()
    if sha(selection_raw) != selection_sha:
        raise ValueError("frozen candidate selection differs")
    selection = json.loads(selection_raw)
    if sha((ROOT/"FIT_PROTOCOL.private.json").read_bytes()) != selection["fit_protocol_sha256"]:
        raise ValueError("selection protocol differs")
    out = ROOT/"eval_r1"; out.mkdir(exist_ok=False)
    raw = Path(protocol["test_file"]).read_bytes(); test = protocol["old_test"]
    if len(raw) != test["bytes"] or sha(raw) != test["sha256"]:
        raise ValueError("historical test identity differs")
    core, pen = module("projection_core_eval", inputs["core"]), module("projection_pen_eval", inputs["pen"])
    data = np.loadtxt(io.BytesIO(raw), delimiter=",", dtype=np.int64)
    features = pen.features(data[:,:16].reshape(3498,8,2).astype(np.float64))["mixed"]
    records = {"parent":inputs["parent"], "old_direct":inputs["old_direct"], "old_CE":inputs["old_CE"], "old_NDU":inputs["old_NDU"]}
    records.update({k:v["candidate"] for k,v in selection["families"].items()})
    result = {"schema":"hepta.wsp.analytic-projection-historical-eval.r1","selection_sha256":selection_sha,
              "historical_test_exposed":True,"new_fit_calls":0,"post_test_selection":False,"models":{}}
    predictions = {}
    started, cpu = time.monotonic(), time.process_time()
    for method, record in records.items():
        checked(record)
        with np.load(record["path"],allow_pickle=False) as archive:
            bank={k:archive[k].copy() for k in archive.files}
        scores=pen.logits(bank,"mixed",features)
        q=core.quality(scores,data[:,16]); predictions[method]=np.asarray(q["predictions"])
        save(out/(method+".logits.private.f64le"),scores.astype("<f8").tobytes())
        save(out/(method+".quality.private.json"),q)
        result["models"][method]={k:q[k] for k in ["samples","correct","accuracy","macro_recall","mean_CE","mean_Brier","terminal_NDU"]}
    expected={"parent":2909,"old_direct":2987,"old_CE":3353,"old_NDU":3354}
    for k,v in expected.items():
        if result["models"][k]["correct"]!=v:raise ValueError("historical comparator replay differs")
    result["paired"]={}
    for method in FAMILIES:
        result["paired"][method]={}
        for comparator in ["parent","old_direct","old_CE","old_NDU"]:
            old=predictions[comparator]==data[:,16];new=predictions[method]==data[:,16]
            result["paired"][method][comparator]={"fixed":int((~old&new).sum()),"regressed":int((old&~new).sum())}
    result.update(status="COMPLETED_HISTORICAL_REPLAY_NO_RESELECTION",feature_passes=1,
                  full_forward_batches=len(records),wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu)
    save(out/"RESULT.private.json",result)
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("action",choices=["prepare","fit","evaluate"])
    for name in ["inputs","native","packed","compiler"]:parser.add_argument("--"+name,type=Path)
    parser.add_argument("--sha256");args=parser.parse_args()
    if args.action=="prepare":
        prepare(args.inputs.resolve(),args.native.resolve(),args.packed.resolve(),args.compiler.resolve())
    elif args.action=="fit":fit(args.sha256)
    else:evaluate(args.sha256)
