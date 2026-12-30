"""One sealed analytic candidate and one original native scorer replay."""
import argparse
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import numpy as np
import scipy
import joint_scale_core as core
import column_shift_core as base
from reference import one_row_construct as ref

PREFIX = "JOINT_SCALE_"


def safe_metrics(logits, targets, slots):
    if not np.isfinite(logits).all():
        return None
    result = ref.metrics(logits, targets, slots)
    json.dumps(result, allow_nan=False)
    return result


def preserve_nonfinite_diagnostics(value, failures, path='record'):
    if isinstance(value, float) and not math.isfinite(value):
        failures.append(path)
        return None
    if isinstance(value, dict):
        return {k: preserve_nonfinite_diagnostics(v, failures, path+'.'+k) for k, v in value.items()}
    if isinstance(value, list):
        return [preserve_nonfinite_diagnostics(v, failures, path+'.'+str(i)) for i, v in enumerate(value)]
    return value


def file_record(path):
    return {"name": path.name, "bytes": path.stat().st_size, "sha256": ref.sha(path)}


def array_records(arrays):
    return {k: {"shape": list(a.shape), "dtype": str(a.dtype), "sha256": ref.array_sha(a)}
            for k, a in sorted(arrays.items())}


def write_npz(path, arrays):
    np.savez_compressed(path, **arrays)
    path.chmod(0o600)


def output_paths(out, names):
    out.mkdir(parents=True, exist_ok=True)
    paths = {name: out/(PREFIX+name) for name in names}
    if any(p.exists() for p in paths.values()):
        raise ValueError("preserve_existing_phase_outputs")
    return paths


def binding(args, load=True):
    protocol, manifest, data = ref.identities(args, load=load)
    if protocol["schema"] != "hepta.joint_scale.protocol.v1":
        raise ValueError("wrong protocol")
    if (protocol["design_activation_floor"] != 6 or protocol["admission_activation_floor"] != 5.5
            or protocol["body_cost_scale"] != 1 or protocol["head_cost_scale"] != 1
            or protocol["scalar_bisections"] != 128 or protocol["candidates"] != 1
            or protocol["storage_profiles"] != ["float32"]
            or protocol["target"]["target_slot_probability"] != "901/1000"
            or protocol["target"]["each_other_slot_probability"] != "99/6000"):
        raise ValueError("fixed target/floor/profile changed")
    sm = json.loads(args.source_manifest.read_text())
    listed = {(args.source_root/r["path"]).resolve() for r in sm["files"]}
    loaded = [__file__, core.__file__, base.__file__, ref.__file__,
              sys.modules['dyadic_norms'].__file__, sys.modules['joint_scale'].__file__]
    if any(Path(path).resolve() not in listed for path in loaded):
        raise ValueError("executing runner or numerical dependency not sealed")
    return protocol, manifest, data


def identity(args, protocol):
    return {"input_sha256": protocol["input_sha256"], "protocol_sha256": args.protocol_sha256,
            "source_manifest_sha256": args.source_manifest_sha256}


def construct_phase(args, protocol, data, started):
    paths = output_paths(args.out, ["CONSTRUCTION_RESULTS.json", "CANDIDATE.private.npz",
        "ANALYTIC.private.npz", "CANDIDATE_MANIFEST.json", "CONSTRUCTION_SEAL.json"])
    record, candidate, analytic = {"id": "single_envelope_scale_float32", "status": "construction_failed"}, {}, {}
    baseline_metrics = None
    targets = base.target_logits(data["target_slots"])
    try:
        rows, z0, c, f0 = base.fixed_graph(data)
        baseline_metrics = safe_metrics(f0, targets, data["target_slots"])
        delta, head_delta, analytic, checks = core.construct(data["h1"], z0[..., rows], c, targets, data["head"][rows], 6, 5.5)
        full64 = data["base_w1"].copy()
        full64[rows] += delta
        head64 = data["base_w3"].copy()
        head64[rows] += head_delta
        if not np.isfinite(full64).all() or not np.isfinite(head64).all():
            raise ValueError("nonfinite_prestorage_parameters")
        with np.errstate(over="ignore", invalid="ignore"):
            stored = full64.astype(np.float32)
            stored_head = head64.astype(np.float32)
        candidate = {"base_w1_f32": stored, "base_w3_f32": stored_head, "selected_rows": rows.astype(np.int64), "targets": targets}
        record.update(checks, selected_rows=rows.tolist(), storage_dtype="float32", candidate_finite=bool(np.isfinite(stored).all() and np.isfinite(stored_head).all()),
            stored_base_w3_sha256=ref.array_sha(stored_head),
            stored_base_w1_sha256=ref.array_sha(stored), original_base_w1_f32_sha256=ref.array_sha(data["base_w1"].astype(np.float32)),
            original_physical_head_sha256=ref.array_sha(data["head"]))
        ideal_data = dict(data, base_w1=full64, base_w3=head64)
        _, ideal = ref.reference(ideal_data)
        analytic["prestorage_full_graph_logits"] = ideal
        record.update(prestorage_metrics=safe_metrics(ideal, targets, data["target_slots"]),
                      prestorage_physical_update=core.physical_cost(data, full64, head64))
        if record["candidate_finite"]:
            zs, fs = ref.reference(dict(data, base_w1=stored.astype(np.float64), base_w3=stored_head.astype(np.float64)))
            analytic["stored_f64_full_graph_logits"] = fs
            record.update(status="stored", stored_metrics=safe_metrics(fs, targets, data["target_slots"]),
                stored_preactivation_max_abs_residual=float(np.max(np.abs(zs[..., rows].reshape(-1, rows.size)-analytic["Z_star"]))),
                stored_physical_update=core.physical_cost(data, stored, stored_head),
                storage_binding=core.parameter_binding(core.parameters(data), core.parameters(data, stored, stored_head), stored, stored_head, rows))
        else:
            record.update(status="storage_nonfinite", reason="No clipping, correction or retry.")
    except Exception as error:
        record.update(status="construction_failed", error={"type": type(error).__name__, "message": str(error)})
    unchanged = True
    try:
        binding(args, load=False)
    except Exception as error:
        unchanged = False
        record["final_identity_error"] = str(error)
    nonfinite_paths = []
    record = preserve_nonfinite_diagnostics(record, nonfinite_paths)
    if nonfinite_paths:
        record.update(status='diagnostic_nonfinite', nonfinite_diagnostic_paths=nonfinite_paths)
    fixed = record.get("storage_binding") or {}
    qualified = bool(record["status"] == "stored" and unchanged and record.get("candidate_finite")
        and fixed.get("all_fields_match_expected") and fixed.get("unselected_body_rows_bitwise_unchanged")
        and fixed.get("unselected_head_coefficients_bitwise_unchanged") and record.get("admission_floor_met_in_binary64"))
    result = {"schema": "hepta.joint_scale.construction.v1", **identity(args, protocol),
        "planned_candidates": 1, "attempted_candidates": 1, "record": record,
        "all_construction_structural_gates_passed": qualified,
        "baseline_f64_metrics": baseline_metrics, "input_and_sources_unchanged": unchanged,
        "production_writes": 0, "new_labels": 0, "selection_or_retry": False,
        "global_QP_optimality_proved": False, "binary64_reference_is_not_interval_bound": True,
        "numpy": np.__version__, "scipy": scipy.__version__, "python": platform.python_version(), "cost": ref.cost(started)}
    write_npz(paths["CANDIDATE.private.npz"], candidate)
    write_npz(paths["ANALYTIC.private.npz"], analytic)
    ref.save(paths["CONSTRUCTION_RESULTS.json"], result)
    ref.save(paths["CANDIDATE_MANIFEST.json"], {"schema": "hepta.joint_scale.candidate_manifest.v1",
        **identity(args, protocol), "candidate": file_record(paths["CANDIDATE.private.npz"]),
        "analytic": file_record(paths["ANALYTIC.private.npz"]),
        "candidate_arrays": array_records(candidate), "analytic_arrays": array_records(analytic)})
    ref.save(paths["CONSTRUCTION_SEAL.json"], {"schema": "hepta.joint_scale.construction_seal.v1",
        **identity(args, protocol), "planned_candidates": 1,
        "files": [file_record(p) for n, p in paths.items() if n != "CONSTRUCTION_SEAL.json"]})
    print(json.dumps({"status": record["status"], "all_construction_structural_gates_passed": qualified,
        "seal_sha256": ref.sha(paths["CONSTRUCTION_SEAL.json"]), "cost": result["cost"]}))
    return qualified


def load_construction(args, protocol):
    if ref.sha(args.construction_seal) != args.construction_seal_sha256:
        raise ValueError("construction seal changed")
    seal = json.loads(args.construction_seal.read_text())
    if seal["schema"] != "hepta.joint_scale.construction_seal.v1" or seal["planned_candidates"] != 1:
        raise ValueError("wrong construction seal")
    if any(seal[k] != v for k, v in identity(args, protocol).items()):
        raise ValueError("construction identity mismatch")
    root = args.construction_seal.parent
    expected = {PREFIX+n for n in ["CONSTRUCTION_RESULTS.json", "CANDIDATE.private.npz", "ANALYTIC.private.npz", "CANDIDATE_MANIFEST.json"]}
    if {r["name"] for r in seal["files"]} != expected or len(seal["files"]) != 4:
        raise ValueError("construction artifact coverage changed")
    for row in seal["files"]:
        path = root/row["name"]
        if path.is_symlink() or file_record(path) != row:
            raise ValueError("construction artifact bytes changed")
    result = json.loads((root/(PREFIX+"CONSTRUCTION_RESULTS.json")).read_text())
    manifest = json.loads((root/(PREFIX+"CANDIDATE_MANIFEST.json")).read_text())
    if any(record.get(k) != v for record in [result, manifest] for k, v in identity(args, protocol).items()):
        raise ValueError("construction result or manifest identity mismatch")
    arrays = {}
    for kind, name in [("candidate", "CANDIDATE.private.npz"), ("analytic", "ANALYTIC.private.npz")]:
        path = root/(PREFIX+name)
        if file_record(path) != manifest[kind]:
            raise ValueError("manifest file mismatch")
        with np.load(path, allow_pickle=False) as z:
            arrays[kind] = {key: z[key].copy() for key in z.files}
        if array_records(arrays[kind]) != manifest[kind+"_arrays"]:
            raise ValueError("array manifest mismatch")
    return result, arrays["candidate"], arrays["analytic"]


def native_forward(data, parameters, torch, calls, label):
    from torch.nn import functional as f
    values = {k: [] for k in ["h1", "z", "h3", "logits"]}
    tensor = lambda x: torch.from_numpy(np.array(x, dtype=np.float32, copy=True, order="C"))
    with torch.no_grad():
        for m in data["marker_m"]:
            calls[label] += 1
            h1 = f.layer_norm(tensor(m[None]), (768,), parameters["base_ln_weight"], parameters["base_ln_bias"], 1e-5)
            z = f.linear(h1, parameters["base_w1"], parameters["base_b1"]).index_add(
                -1, torch.arange(4), f.linear(f.linear(h1, parameters["a1"]), parameters["b1"]))
            h3 = f.gelu(z, approximate="none")
            logits = f.linear(h3, parameters["base_w3"][None], parameters["base_b3"]).index_add(
                -1, torch.tensor([0]), f.linear(f.linear(h3, parameters["a3"]), parameters["b3"])).squeeze(-1)
            for key, value in [("h1", h1), ("z", z), ("h3", h3), ("logits", logits)]:
                values[key].append(value[0].numpy().copy())
    return {key: np.stack(value) for key, value in values.items()}


def native_phase(args, protocol, data, started):
    paths = output_paths(args.out, ["NATIVE_RESULTS.json", "NATIVE_ARRAYS.private.npz",
        "ORIGINAL_PARAMETERS.private.npz", "FINAL_PARAMETERS.private.npz", "PARAMETER_MANIFEST.json"])
    record, arrays, original, final = {"status": "native_failed"}, {}, {}, {}
    checks, calls = {}, {"baseline_scorer_forwards": 0, "candidate_scorer_forwards": 0}
    baseline_ok, original_unchanged = False, False
    parameter_checks, torch_version = None, None
    try:
        import torch
        torch_version = str(torch.__version__)
        if torch_version != "2.13.0+cpu" or torch.version.cuda is not None or torch.version.hip is not None:
            raise ValueError("original Torch 2.13 CPU required")
        torch.set_num_threads(1)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        fit, candidate, analytic = load_construction(args, protocol)
        if not fit["all_construction_structural_gates_passed"] or not fit["input_and_sources_unchanged"] or fit["record"]["status"] != "stored":
            raise ValueError("construction_not_qualified_for_native")
        rows = base.selected_rows(data["head"])
        targets = base.target_logits(data["target_slots"])
        if (set(candidate) != {"base_w1_f32", "base_w3_f32", "selected_rows", "targets"}
                or candidate["selected_rows"].dtype != np.int64
                or not np.array_equal(rows, candidate["selected_rows"])
                or not np.array_equal(targets, candidate["targets"])):
            raise ValueError("fixed selection or target changed")
        stored = candidate["base_w1_f32"]
        stored_head = candidate["base_w3_f32"]
        if stored_head.shape != (768,) or stored_head.dtype != np.float32 or not np.isfinite(stored_head).all():
            raise ValueError("complete stored head invalid")
        if ref.array_sha(stored_head) != fit["record"]["stored_base_w3_sha256"]:
            raise ValueError("stored head identity mismatch")
        if stored.shape != (768, 768) or stored.dtype != np.float32 or not np.isfinite(stored).all():
            raise ValueError("complete stored body invalid")
        if ref.array_sha(stored) != fit["record"]["stored_base_w1_sha256"]:
            raise ValueError("stored parameter identity mismatch")
        original = core.parameters(data)
        fixed = {key: torch.from_numpy(value.copy()) for key, value in original.items()}
        baseline = native_forward(data, fixed, torch, calls, "baseline_scorer_forwards")
        arrays.update({"baseline_"+k: v for k, v in baseline.items()})
        for key, target_key in [("h1", "h1"), ("z", "native_z"), ("h3", "captured_h3"), ("logits", "captured_logits")]:
            target = data[target_key].astype(np.float32)
            checks[key] = {"bitwise_equal": bool(np.array_equal(baseline[key].view(np.uint32), target.view(np.uint32))),
                "finite": bool(np.isfinite(baseline[key]).all()), "actual_sha256": ref.array_sha(baseline[key]),
                "target_sha256": ref.array_sha(target)}
        baseline_ok = all(row["bitwise_equal"] and row["finite"] for row in checks.values())
        record["baseline_metrics"] = safe_metrics(baseline["logits"], targets, data["target_slots"])
        original_unchanged = all(ref.array_sha(fixed[k].numpy()) == ref.array_sha(v) for k, v in original.items())
        if not baseline_ok or not original_unchanged:
            raise ValueError("original_graph_baseline_not_qualified")
        actual_parameters = {key: value.clone() for key, value in fixed.items()}
        actual_parameters["base_w1"] = torch.from_numpy(stored.copy())
        actual_parameters["base_w3"] = torch.from_numpy(stored_head.copy())
        actual = native_forward(data, actual_parameters, torch, calls, "candidate_scorer_forwards")
        final = {key: value.detach().cpu().contiguous().numpy().copy() for key, value in actual_parameters.items()}
        parameter_checks = core.parameter_binding(original, final, stored, stored_head, rows)
        arrays.update({"candidate_"+k: v for k, v in actual.items()})
        finite = all(np.isfinite(value).all() for value in actual.values())
        record.update(status="replayed" if finite else "native_nonfinite", native_finite=finite,
            native_logits_sha256=ref.array_sha(actual["logits"]),
            captured_h1_bitwise_unchanged=bool(np.array_equal(actual["h1"].view(np.uint32), baseline["h1"].view(np.uint32))),
            actual_parameter_buffers_archived=True)
        if finite:
            record.update(native_metrics=safe_metrics(actual["logits"], targets, data["target_slots"]),
                native_preactivation_max_abs_residual=float(np.max(np.abs(actual["z"][..., rows].reshape(-1, rows.size).astype(float)-analytic["Z_star"]))),
                max_abs_native_vs_stored_f64=float(np.max(np.abs(actual["logits"].astype(float)-analytic["stored_f64_full_graph_logits"]))),
                stored_physical_update=core.physical_cost(data, final["base_w1"], final["base_w3"]))
        original_unchanged = all(ref.array_sha(fixed[k].numpy()) == ref.array_sha(v) for k, v in original.items())
        if torch.cuda.is_initialized():
            raise ValueError("unexpected CUDA initialization")
    except Exception as error:
        record.update(status="native_failed", error={"type": type(error).__name__, "message": str(error)})
    unchanged = True
    try:
        binding(args, load=False)
        load_construction(args, protocol)
    except Exception as error:
        unchanged = False
        record["final_identity_error"] = str(error)
    nonfinite_paths = []
    record = preserve_nonfinite_diagnostics(record, nonfinite_paths)
    if nonfinite_paths:
        record.update(status='diagnostic_nonfinite', nonfinite_diagnostic_paths=nonfinite_paths)
    write_npz(paths["NATIVE_ARRAYS.private.npz"], arrays)
    write_npz(paths["ORIGINAL_PARAMETERS.private.npz"], original)
    write_npz(paths["FINAL_PARAMETERS.private.npz"], final)
    ref.save(paths["PARAMETER_MANIFEST.json"], {"schema": "hepta.joint_scale.actual_parameter_buffers.v1",
        **identity(args, protocol), "construction_seal_sha256": args.construction_seal_sha256,
        "original_arrays": array_records(original), "final_arrays": array_records(final),
        "binding": parameter_checks,
        "archives": [file_record(paths[n]) for n in ["ORIGINAL_PARAMETERS.private.npz", "FINAL_PARAMETERS.private.npz"]]})
    qualified = bool(record["status"] == "replayed" and baseline_ok and original_unchanged and unchanged and record.get("native_finite")
        and record.get("captured_h1_bitwise_unchanged") and parameter_checks
        and parameter_checks["all_fields_match_expected"] and parameter_checks["unselected_body_rows_bitwise_unchanged"]
        and parameter_checks["unselected_head_coefficients_bitwise_unchanged"]
        and calls == {"baseline_scorer_forwards": 6, "candidate_scorer_forwards": 6})
    result = {"schema": "hepta.joint_scale.native.v1", **identity(args, protocol),
        "construction_seal_sha256": args.construction_seal_sha256, "record": record,
        "baseline": checks, "baseline_all_bitwise_equal": baseline_ok,
        "original_parameter_buffers_unchanged": original_unchanged, "parameter_binding": parameter_checks,
        "all_native_structural_gates_passed": qualified, "strict_real_probability_bound_completed": False,
        "input_sources_and_construction_unchanged": unchanged,
        "artifacts": [file_record(p) for n, p in paths.items() if n != "NATIVE_RESULTS.json"],
        "torch": torch_version, "dtype": "torch.float32", "per_group_shape": [1, 7, 768],
        "groups_concatenated": False, "calls": calls, "forward_counts_are_started_calls": True, "encoder_forwards": 0,
        "production_writes": 0, "selection_or_retry": False,
        "cost_includes_lazy_torch_import": True, "cost": ref.cost(started)}
    ref.save(paths["NATIVE_RESULTS.json"], result)
    print(json.dumps({"status": record["status"], "all_native_structural_gates_passed": qualified,
        "native_result_sha256": ref.sha(paths["NATIVE_RESULTS.json"]), "cost": result["cost"]}))
    return qualified


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["construct", "native"], required=True)
    for name in ["inputs", "input-manifest", "protocol", "source-manifest", "source-root", "out"]:
        p.add_argument("--"+name, type=Path, required=True)
    for name in ["protocol-sha256", "source-manifest-sha256"]:
        p.add_argument("--"+name, required=True)
    p.add_argument("--construction-seal", type=Path)
    p.add_argument("--construction-seal-sha256")
    args = p.parse_args()
    os.umask(0o077)
    if any(os.environ.get(k) != "1" for k in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]):
        raise ValueError("fixed single-thread environment required")
    if args.stage == "native" and (args.construction_seal is None or not args.construction_seal_sha256):
        raise ValueError("sealed construction required before native")
    started = time.perf_counter()
    protocol, _, data = binding(args)
    if args.stage == "construct":
        qualified = construct_phase(args, protocol, data, started)
    else:
        qualified = native_phase(args, protocol, data, started)
    return 0 if qualified else 1


if __name__ == "__main__":
    raise SystemExit(main())
