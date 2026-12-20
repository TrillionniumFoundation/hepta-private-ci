"""Full canonical forward on previously exposed calibration, with restoration."""

import argparse
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import sys
import time
import traceback
import types

import numpy as np

HERE = Path(__file__).resolve().parent
SPLITS = ("adaptation_calibration", "protection_calibration")
SOURCE_NAMES = ("calibration_forward.py", "PROTOCOL.json",
                "original_worker/natural_protocol.py", "original_worker/natural_runtime.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def regular(path):
    path = Path(path)
    require(path.is_absolute(), "absolute input path required")
    require(not any(item.is_symlink() for item in (path, *path.parents)), "symlink inputs are forbidden")
    require(path.is_file(), "regular input file required: " + str(path))
    return path


def admit(path, expected, identities):
    path = regular(path)
    require(re.fullmatch("[0-9a-f]{64}", expected) is not None, "invalid SHA256 pin")
    actual = sha(path)
    require(actual == expected, "SHA256 mismatch: " + str(path))
    identities[str(path)] = {"sha256": actual, "bytes": path.stat().st_size}
    return path


def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def load_pinned_runtime(args, protocol, identities):
    freeze = json.loads(admit(args.source_manifest, args.source_manifest_sha256, identities).read_text())
    require(freeze["schema"] == "pft.calibration-forward.source-freeze.v1", "source freeze schema mismatch")
    require(set(freeze["files"]) == set(SOURCE_NAMES), "unexpected source freeze set")
    for name in SOURCE_NAMES:
        admit(HERE / name, freeze["files"][name], identities)
    for name, expected in protocol["original_worker_sha256"].items():
        require(freeze["files"]["original_worker/" + name] == expected, "original worker source mismatch")
    # Compile the verified source bytes directly. No old .pyc is consulted.
    for stem in ("natural_protocol", "natural_runtime"):
        require(stem not in sys.modules, "unexpected prior module import: " + stem)
        path = HERE / "original_worker" / (stem + ".py")
        source = path.read_bytes()
        require(hashlib.sha256(source).hexdigest() == protocol["original_worker_sha256"][stem + ".py"], "worker changed before import")
        module = types.ModuleType(stem)
        module.__file__ = str(path)
        sys.modules[stem] = module
        exec(compile(source, str(path), "exec"), module.__dict__)
    return sys.modules["natural_runtime"]


def validate_split(data, info, vocabulary, context):
    require(set(data) == {"contexts", "labels", "positions", "row_ids"}, "unexpected calibration NPZ keys")
    rows = info["rows"]
    x, y, positions, row_ids = (data[name] for name in ("contexts", "labels", "positions", "row_ids"))
    require(x.shape == (rows, context) and y.shape == (rows,), "calibration context/label shape mismatch")
    require(x.dtype == np.dtype("<i8") and y.dtype == np.dtype("<i8"), "calibration token dtype mismatch")
    require(bool(np.all((x >= 0) & (x < vocabulary))) and bool(np.all((y >= 0) & (y < vocabulary))), "calibration token outside vocabulary")
    require(positions.shape == (rows,) and positions.dtype == np.dtype("<i8"), "position schema mismatch")
    first, last = info["start"] + context, info["end"] - 1
    expected = np.array([first + j * (last - first) // (rows - 1) for j in range(rows)], dtype="<i8")
    require(np.array_equal(positions, expected), "calibration positions disagree with frozen partition")
    require(row_ids.shape == (rows,) and row_ids.dtype.kind == "U", "row identity schema mismatch")
    calculated = [hashlib.sha256(a.astype("<i8", copy=False).tobytes() + np.asarray([b], dtype="<i8").tobytes()).hexdigest() for a, b in zip(x, y)]
    require(calculated == row_ids.tolist(), "context/label row identities disagree")
    require(hashlib.sha256(("\n".join(calculated) + "\n").encode()).hexdigest() == info["row_ids_sha256"], "row identity collection mismatch")
    return {"contexts": x, "labels": y}


def load_calibration_inputs(root, protocol, identities):
    root = Path(root)
    manifest_path = admit(root / "INPUT_MANIFEST.json", protocol["input_manifest_sha256"], identities)
    manifest = json.loads(manifest_path.read_text())
    require(manifest["profile"] == protocol["original_profile"] and manifest["protocol_blob"] == protocol["original_protocol_blob"], "input profile mismatch")
    panels = {}
    # Deliberately never iterate the other manifest splits or open their files.
    for name in SPLITS:
        info = manifest["splits"][name]
        expected = protocol["calibration_splits"][name]
        require(info["file"] == name + ".npz" and info["sha256"] == expected["sha256"] and info["rows"] == expected["rows"], "calibration split identity mismatch")
        path = admit(root / (name + ".npz"), expected["sha256"], identities)
        with np.load(path, allow_pickle=False) as archive:
            data = {key: archive[key].copy() for key in archive.files}
        panels[name] = validate_split(data, info, protocol["vocabulary"], protocol["context"])
    return panels


def validate_candidate(data, protocol):
    required = {"delta", "classes"}
    optional = {"installed_delta", "installed_rows"}
    require(set(data) in (required, required | optional), "unexpected candidate keys")
    classes, delta = data["classes"], data["delta"]
    require(classes.shape == (protocol["writable_classes"],) and classes.dtype.kind in "iu", "candidate class schema mismatch")
    require(np.array_equal(classes, np.unique(classes)), "candidate class order mismatch")
    require(bool(np.all((classes >= 0) & (classes < protocol["vocabulary"]))), "candidate class outside vocabulary")
    require(delta.dtype == np.dtype("float64") and delta.shape == (protocol["features"], len(classes)) and bool(np.all(np.isfinite(delta))), "candidate delta schema mismatch")
    if optional.issubset(data):
        require(data["installed_delta"].shape == delta.shape and data["installed_delta"].dtype == np.dtype("float64") and bool(np.all(np.isfinite(data["installed_delta"]))), "effective candidate delta schema mismatch")
        require(data["installed_rows"].shape == delta.T.shape and data["installed_rows"].dtype == np.dtype("float32") and bool(np.all(np.isfinite(data["installed_rows"]))), "candidate F32 rows schema mismatch")
    return data


def load_candidates(args, protocol, identities):
    require(args.ray_result_sha256 == protocol["ray_result_sha256"], "unregistered ray result SHA256")
    result_path = admit(args.ray_result, args.ray_result_sha256, identities)
    result = json.loads(result_path.read_text())
    require(result["protocol_id"] == protocol["ray_protocol_id"] and result["complete"] is True, "ray result protocol/status mismatch")
    require(result["winner_selected"] is False and result["final_data_loaded"] is False and result["fresh_holdout_claim"] is False, "ray result scope mismatch")
    require(result["source_sha256"] == protocol["ray_source_sha256"], "ray source identity mismatch")
    for key, expected in protocol["ray_input_sha256"].items():
        require(result["input_identities"][key]["sha256"] == expected, "ray input identity mismatch")
    require(set(result["proposals"]) == set(protocol["proposal_order"]), "ray proposal set mismatch")
    candidates = {}
    for name in protocol["proposal_order"]:
        report = result["proposals"][name]
        require(report["numerical_solve_completed"] is True, "ray proposal has no solved candidate")
        artifact = report["candidate_artifact"]
        require(artifact["filename"] == name + "_RAY_CANDIDATE.npz" and artifact["exact_npz_readback_verified"] is True, "ray artifact identity mismatch")
        require(artifact["sha256"] == protocol["candidate_artifacts"][name]["sha256"] and artifact["file_bytes"] == protocol["candidate_artifacts"][name]["file_bytes"], "unregistered candidate artifact")
        path = admit(result_path.parent / artifact["filename"], artifact["sha256"], identities)
        require(path.stat().st_size == artifact["file_bytes"], "candidate byte count mismatch")
        with np.load(path, allow_pickle=False) as archive:
            candidate = {key: archive[key].copy() for key in archive.files}
        candidates[name] = validate_candidate(candidate, protocol)
    require(all(np.array_equal(candidate["classes"], candidates[protocol["proposal_order"][0]]["classes"]) for candidate in candidates.values()), "candidate writable class sets differ")
    return candidates


def collect_forward(model, contexts, protocol, counts, stage):
    import torch
    record = counts.setdefault(stage, {"canonical_calls": 0, "prompts": 0, "input_token_visits": 0, "wall_seconds": 0.0, "cpu_seconds": 0.0})
    hidden, logits = [], []
    for start in range(0, len(contexts), protocol["batch"]):
        tokens = torch.from_numpy(contexts[start:start + protocol["batch"]].copy())
        wall, cpu = time.perf_counter(), time.process_time()
        with torch.inference_mode():
            observed = model(input_ids=tokens, use_cache=False, return_dict=True,
                             output_hidden_states=True, logits_to_keep=1)
        require(observed.logits.shape == (len(tokens), 1, protocol["vocabulary"]), "canonical last-token logits schema mismatch")
        require(observed.hidden_states is not None, "canonical hidden states unavailable")
        h = observed.hidden_states[-1][:, -1, :].detach().cpu()
        z = observed.logits[:, -1, :].detach().cpu()
        require(h.dtype == torch.float32 and z.dtype == torch.float32, "canonical forward must execute in F32")
        require(h.shape == (len(tokens), protocol["features"]) and torch.isfinite(h).all().item() and torch.isfinite(z).all().item(), "nonfinite or malformed canonical forward")
        hidden.append(h.numpy().copy())
        logits.append(z.numpy().copy())
        record["canonical_calls"] += 1
        record["prompts"] += len(tokens)
        record["input_token_visits"] += tokens.numel()
        record["wall_seconds"] += time.perf_counter() - wall
        record["cpu_seconds"] += time.process_time() - cpu
    return np.concatenate(hidden), np.concatenate(logits)


def logsumexp_rows(logits):
    maximum = logits.max(axis=1)
    return maximum + np.log(np.exp(logits - maximum[:, None]).sum(axis=1))


def score_panel(logits, labels, reference=None, batch=16):
    nll, top1, kl01, kl10, changes, margins = [], [], [], [], [], []
    maximum_change = 0.0
    for start in range(0, len(labels), batch):
        z = logits[start:start + batch].astype(np.float64)
        y = labels[start:start + batch]
        row = np.arange(len(y))
        logz = logsumexp_rows(z)
        nll.append(logz - z[row, y])
        winner = z.argmax(axis=1)
        top1.append(winner)
        if reference is not None:
            parent = reference[start:start + batch].astype(np.float64)
            parent_winner = parent.argmax(axis=1)
            lp0, lp1 = parent - logsumexp_rows(parent)[:, None], z - logz[:, None]
            kl01.append(np.sum(np.exp(lp0) * (lp0 - lp1), axis=1))
            kl10.append(np.sum(np.exp(lp1) * (lp1 - lp0), axis=1))
            changes.append(winner != parent_winner)
            maximum_change = max(maximum_change, float(np.max(np.abs(z - parent))))
            kept = z[row, parent_winner].copy()
            z[row, parent_winner] = -np.inf
            margins.append(kept - z.max(axis=1))
    nll, top1 = np.concatenate(nll), np.concatenate(top1)
    summary = {"rows": len(labels), "full_vocabulary": logits.shape[1], "nll": float(nll.mean()),
               "top1_accuracy": float(np.mean(top1 == labels)), "labels_source": "previously exposed calibration",
               "fresh_holdout_claim": False}
    arrays = {"nll": nll, "top1": top1}
    if reference is not None:
        kl01, kl10, changes, margins = (np.concatenate(x) for x in (kl01, kl10, changes, margins))
        summary.update(kl_parent_to_candidate_mean=float(kl01.mean()), kl_parent_to_candidate_max=float(kl01.max()),
                       kl_candidate_to_parent_mean=float(kl10.mean()), kl_candidate_to_parent_max=float(kl10.max()),
                       top1_changes=int(changes.sum()), minimum_parent_winner_margin=float(margins.min()),
                       maximum_logit_change=maximum_change)
        arrays.update(kl_parent_to_candidate=kl01, kl_candidate_to_parent=kl10, top1_changed=changes, parent_winner_margin=margins)
    return summary, arrays


def prediction_diagnostics(parent_hidden, parent_logits, actual_hidden, actual_logits, effective_delta, classes, batch):
    maximum_error = 0.0
    maximum_unwritable_change = 0.0
    writable = np.zeros(parent_logits.shape[1], dtype=bool)
    writable[classes] = True
    for start in range(0, len(parent_hidden), batch):
        z = parent_logits[start:start + batch].astype(np.float64)
        predicted = z.copy()
        predicted[:, classes] += parent_hidden[start:start + batch].astype(np.float64) @ effective_delta
        actual = actual_logits[start:start + batch].astype(np.float64)
        maximum_error = max(maximum_error, float(np.max(np.abs(actual - predicted))))
        maximum_unwritable_change = max(maximum_unwritable_change, float(np.max(np.abs(actual[:, ~writable] - z[:, ~writable]))))
    return {"parent_hidden_words_unchanged": parent_hidden.tobytes() == actual_hidden.tobytes(),
            "maximum_hidden_difference": float(np.max(np.abs(actual_hidden.astype(np.float64) - parent_hidden.astype(np.float64)))),
            "maximum_actual_vs_affine_prediction_error": maximum_error,
            "maximum_unwritable_logit_change": maximum_unwritable_change,
            "scope": "measured at these calibration rows and this candidate only",
            "uniform_alpha_rounding_bound_claim": False, "unseen_input_guarantee": False}


def save_observations(runtime, output, name, arrays):
    path = output / (name + "_CALIBRATION_FORWARD.npz")
    digest = runtime.save_npz(path, **arrays)
    return {"filename": path.name, "sha256": digest, "file_bytes": path.stat().st_size,
            "numpy_array_bytes": sum(item.nbytes for item in arrays.values())}


def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    output = Path(args.out)
    require(output.is_absolute(), "absolute output directory required")
    output.mkdir(parents=True, exist_ok=False)
    identities, counts, proposals = {}, {}, {}
    identity = None
    stage = "source_admission"
    try:
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        runtime = load_pinned_runtime(args, protocol, identities)
        write_json(output / "STARTED.json", {"protocol_id": protocol["id"], "source_manifest_sha256": args.source_manifest_sha256,
                   "ray_result_sha256": args.ray_result_sha256, "fresh_holdout_claim": False, "final_data_allowed": False})
        stage = "input_admission"
        admit(args.model, protocol["model_sha256"], identities)
        admit(args.config, protocol["config_sha256"], identities)
        panels = load_calibration_inputs(args.inputs, protocol, identities)
        candidates = load_candidates(args, protocol, identities)
        require(all(os.environ.get(name) == str(protocol["threads"]) for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")), "fixed thread environment required before interpreter start")
        require(os.environ.get("HF_HUB_OFFLINE") == "1" and os.environ.get("TRANSFORMERS_OFFLINE") == "1", "offline model loading environment required")
        stage = "parent_load"
        import torch
        require(str(torch.__version__) == protocol["required_torch"] and torch.version.hip is None and torch.version.cuda is None, "new CPU Torch environment differs from the preregistered build")
        runtime.set_threads()
        model, model_meta = runtime.load_model(types.SimpleNamespace(model=args.model, config=args.config))
        model_meta["historical_runtime_qualification_transferred"] = False
        model_meta["historical_torch_build"] = protocol["historical_torch"]
        require("logits_to_keep" in inspect.signature(model.forward).parameters, "canonical API lacks logits_to_keep")
        classes = candidates[protocol["proposal_order"][0]]["classes"]
        identity = runtime.ParentIdentity(model, classes)
        parent_arrays, parent_summary, parent_data = {}, {}, {}
        for name in SPLITS:
            stage = "parent/" + name
            h, z = collect_forward(model, panels[name]["contexts"], protocol, counts, stage)
            parent_data[name] = (h, z)
            summary, metrics = score_panel(z, panels[name]["labels"], batch=protocol["batch"])
            summary["logits_sha256"] = runtime.array_sha(z)
            parent_summary[name] = summary
            parent_arrays.update({name + "_hidden": h, name + "_logits": z})
            parent_arrays.update({name + "_" + key: value for key, value in metrics.items()})
        parent_artifact = save_observations(runtime, output, "PARENT", parent_arrays)
        write_json(output / "PARENT.json", {"panels": parent_summary, "artifact": parent_artifact, "model": model_meta})
        del parent_arrays
        for name in protocol["proposal_order"]:
            candidate = candidates[name]
            arm_arrays, arm_panels = {}, {}
            stage = name + "/installation"
            with identity.install(candidate["delta"]) as (effective, install_record):
                actual_rows = identity.head.weight.detach().index_select(0, identity.index).cpu().numpy().copy()
                if "installed_rows" in candidate:
                    require(actual_rows.tobytes() == candidate["installed_rows"].tobytes(), "actual installed words differ from frozen candidate artifact")
                    require(effective.tobytes() == candidate["installed_delta"].tobytes(), "actual effective delta differs from frozen artifact")
                arm_arrays.update(installed_rows=actual_rows, installed_delta=effective, classes=classes)
                for panel in SPLITS:
                    stage = name + "/" + panel
                    h, z = collect_forward(model, panels[panel]["contexts"], protocol, counts, stage)
                    parent_h, parent_z = parent_data[panel]
                    summary, metrics = score_panel(z, panels[panel]["labels"], parent_z, protocol["batch"])
                    summary.update(nll_change=summary["nll"] - parent_summary[panel]["nll"],
                                   strict_parent_margin_tau_satisfied=summary["minimum_parent_winner_margin"] >= protocol["tau"],
                                   logits_sha256=runtime.array_sha(z),
                                   prediction=prediction_diagnostics(parent_h, parent_z, h, z, effective, classes, protocol["batch"]))
                    arm_panels[panel] = summary
                    arm_arrays.update({panel + "_hidden": h, panel + "_logits": z})
                    arm_arrays.update({panel + "_" + key: value for key, value in metrics.items()})
            # The context manager restores and verifies every parameter before publication.
            identity.check_parent()
            artifact = save_observations(runtime, output, name, arm_arrays)
            report = {"panels": arm_panels, "installation": dict(install_record), "artifact": artifact,
                      "restoration_verified": True, "fresh_holdout_claim": False,
                      "protection_top1_preserved_on_exposed_calibration": arm_panels["protection_calibration"]["top1_changes"] == 0}
            proposals[name] = report
            write_json(output / (name + ".json"), report)
            del arm_arrays
        stage = "final_identity_check"
        identity.check_parent()
        require(runtime.parameter_sha(model) == model_meta["parent_parameter_sha256"], "final full parent parameter identity mismatch")
        for path, info in identities.items():
            require(sha(regular(path)) == info["sha256"], "input or source changed during execution")
        result = {"protocol_id": protocol["id"], "complete": True, "model": model_meta,
                  "parent": parent_summary, "parent_artifact": parent_artifact, "proposals": proposals,
                  "source_manifest_sha256": args.source_manifest_sha256, "ray_result_sha256": args.ray_result_sha256,
                  "input_and_source_identities": identities, "canonical_forward_counts": counts,
                  "loader_probe": model_meta["canonical_last_readout_parity"], "parent_restored": True,
                  "model_files_modified": False, "winner_selected": False, "final_data_loaded": False,
                  "fresh_holdout_claim": False, "deployment_claim": False,
                  "cost": {"wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
                           "admitted_file_bytes": sum(info["bytes"] for info in identities.values()),
                           "scope": "fresh parent plus two installed candidates on complete exposed calibration, including admission, loader probes, installation readback, restoration, artifacts and final hashes"}}
        write_json(output / "CALIBRATION_FORWARD_RESULT.json", result)
        return result
    except Exception as error:
        write_json(output / "FAILED.json", {"complete": False, "stage": stage, "error_type": type(error).__name__,
                   "error": str(error), "traceback": traceback.format_exc(), "canonical_forward_counts": counts,
                   "completed_proposals": list(proposals), "installation_records": [] if identity is None else identity.records,
                   "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "config", "inputs", "source-manifest", "source-manifest-sha256", "ray-result", "ray-result-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    result = execute(args)
    print(json.dumps({"complete": result["complete"], "protocol_id": result["protocol_id"], "out": args.out}))


if __name__ == "__main__":
    main()


