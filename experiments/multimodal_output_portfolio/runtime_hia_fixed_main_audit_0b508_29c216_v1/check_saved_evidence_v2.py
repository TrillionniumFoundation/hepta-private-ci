"""Read saved source/evidence only. Never import or invoke audited candidates."""
import ast
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import struct
from collections import Counter

ROOT = Path(__file__).resolve().parent
CANON = ROOT / "canonical"
R = "research/hcsn_foundation_20261227/"
D = "tools/hcsn/direct_stem_20261227/"
F = "tools/hcsn/foundation_20261227/"
CHECKS = []


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads((CANON / path).read_bytes())


def check(name, passed, detail=None):
    item = {"name": name, "passed": bool(passed)}
    if detail is not None:
        item["detail"] = detail
    CHECKS.append(item)


def all_reported_passes(obj):
    """Traverse every saved pass flag; this does not re-run any numerical gate."""
    if isinstance(obj, dict):
        return all((value is True if key == "passed" else all_reported_passes(value))
                   for key, value in obj.items())
    if isinstance(obj, list):
        return all(all_reported_passes(value) for value in obj)
    return True


def source_pin(name):
    return sha((CANON / D / name).resolve().read_bytes())


def create_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise RuntimeError("new report readback mismatch")
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def inventory():
    plans = [json.loads((ROOT / path).read_bytes()) for path in
             ["FETCH_PLAN.json", "FETCH_DEPENDENCIES_PLAN.json",
              "FETCH_PRODUCTION_BOUNDARY_PLAN.json"]]
    entries, syntax = [], []
    for entry in [item for plan in plans for item in plan["selected"]]:
        raw = (CANON / entry["path"]).read_bytes()
        blob = hashlib.sha1(("blob %d\0" % len(raw)).encode() + raw).hexdigest()
        check("source_blob:%03d" % entry["id"], blob == entry["blob_sha"])
        if "bytes" in entry:
            check("source_size:%03d" % entry["id"], len(raw) == entry["bytes"])
        item = dict(entry, bytes=len(raw), sha256=sha(raw))
        entries.append(item)
        if entry["path"].endswith(".py"):
            tree = ast.parse(raw, filename=entry["path"])
            # Parsing is a syntax inventory, not import/compile execution.
            syntax.append({"path": entry["path"], "classes": sum(isinstance(n, ast.ClassDef) for n in ast.walk(tree)),
                           "functions": sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))})
    saved = json.loads((ROOT / "INVENTORY_VERIFICATION.json").read_bytes())
    check("complete_path_delta_counts", saved["change_counts"] == {"added": 172, "modified": 4, "removed": 0})
    changes = saved["changes"]
    check("complete_path_delta_size", len(changes) == 176)
    check("no_codex_rs_delta", not any(x["path"].startswith("codex-rs/") for x in changes))
    changed = {x["path"] for x in changes}
    covered = sorted(changed.intersection(x["path"] for x in entries))
    return {"entries": entries, "total_bytes": sum(x["bytes"] for x in entries),
            "python_syntax": syntax, "changed_bodies_read": covered,
            "changed_bodies_not_fetched": sorted(changed - set(covered)),
            "base": saved["base"], "head": plans[0]["fixed_main"]}


def event_evidence():
    construction = read(R + "direct_stem/construction_receipt.json")
    reports = read(R + "direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.json")
    evidence_index = read(R + "direct_stem/DIRECT_EVIDENCE_INDEX.json")
    index = {item["path"]: item for item in evidence_index["files"]}
    by_construction = {x["preset"]: x for x in construction["models"]}
    by_review = {x["preset"]: x for x in reports["cases"]}
    cases, version_differences = [], []
    for preset, width, layers in [("0.1B", 1024, 24), ("0.5B", 2048, 30), ("1B", 2560, 38)]:
        path = R + "direct_stem/remote_evidence/qualification/" + preset + "_cuda.json"
        raw = (CANON / path).read_bytes()
        result = json.loads(raw)
        known = index["qualification/" + preset + "_cuda.json"]
        check(preset + ":original_report_identity", len(raw) == known["bytes"] and sha(raw) == known["sha256"])
        check(preset + ":normal_complete_record", result["status"] == "completed" and result["passed"] is True)
        check(preset + ":18_saved_gates", len(result["checks"]) == 18 and all_reported_passes(result["checks"]))
        inv = result["checks"]["actual_parameter_inventory"]
        expected_count = 4 * layers * width * (width + 1) + 61 * width + 28
        records = inv["records"]
        check(preset + ":full_saved_parameter_layout",
              len(records) == 16 + 8 * layers and len({x["name"] for x in records}) == len(records)
              and all(x["numel"] == math.prod(x["shape"]) and x["dtype"] == "torch.float32"
                      and x["requires_grad"] is False for x in records)
              and sum(x["numel"] for x in records) == expected_count == inv["actual_scalars"]
              == inv["independent_formula_scalars"] == inv["expected_scalars"]
              and inv["parameter_tensors"] == inv["unique_nonaliased_tensor_starts"] == len(records)
              and inv["f32_payload_bytes"] == expected_count * 4 and inv["buffers"] == 0)
        sites = result["checks"]["all_parameter_sites_consumed"]["actual_calls"]
        check(preset + ":all_recorded_linear_sites_once", len(sites) == 8 + 4 * layers and all(type(x) is int and x == 1 for x in sites.values()))
        check(preset + ":finite_declared_profile", result["input_shape"] == [4, 6, 32]
              and result["profile"]["dtype"] == "float32" and result["profile"]["state_dtype"] == "float32"
              and result["profile"]["torch"] == "2.13.0+rocm7.14.0"
              and result["profile"]["device_name"] == "AMD Radeon 890M Graphics")
        check(preset + ":quality_authority_not_claimed", all(result[x] is False for x in
              ["semantic_quality_claim", "NDU_quality_claim", "calibration_claim", "production_admission"])
              and result["gradient_steps"] == result["optimizer_steps"] == 0)
        check(preset + ":cpu_gpu_diagnostic_separate", "cpu_vs_requested_device" not in result["checks"]
              and all_reported_passes(result["cpu_vs_requested_device"]))
        for mode in ["cold_reload_exact_same_profile", "rollback_exact", "future_cannot_change_prefix"]:
            check(preset + ":recorded_exact_" + mode,
                  all(v["maximum_absolute_difference"] == 0 for v in result["checks"][mode]["outputs"].values()))
        mismatches = []
        for name, expected in result["source_pins"].items():
            observed = source_pin(name)
            if observed != expected:
                mismatches.append({"path": name, "actual_v1_pin": expected, "current_main_pin": observed})
        check(preset + ":v1_v2_source_difference_limited", {x["path"] for x in mismatches} == {"qualify.py", "qualification_helpers.py"})
        version_differences.append({"preset": preset, "differences": mismatches})
        check(preset + ":construction_binding", by_construction[preset]["counts"] == result["initial_load"]["counts"]
              and by_construction[preset]["manifest_sha256"] == result["initial_load"]["manifest_sha256"])
        rawpin = result["raw_outputs"]
        ip = index["qualification/" + preset + "_cuda_artifacts/numerical_outputs.npz"]
        check(preset + ":raw_npz_metadata_join", rawpin["bytes"] == ip["bytes"] and rawpin["sha256"] == ip["sha256"])
        check(preset + ":review_report_join", sha(raw) == by_review[preset]["report_sha256"]
              and expected_count == by_review[preset]["parameters"])
        cases.append({"preset": preset, "width": width, "layers": layers, "parameter_count": expected_count,
                      "parameter_tensors": len(records), "linear_sites": len(sites), "state_scalars_per_item": 2 * layers * width,
                      "f32_payload_bytes": expected_count * 4,
                      "physical_checkpoint_bytes_reported": result["initial_load"]["counts"]["physical_bytes"],
                      "recorded_check_count": len(result["checks"]), "profile": result["profile"],
                      "raw_npz": rawpin, "raw_npz_fetched_or_rehashed_in_this_review": False,
                      "saved_seq_parallel_max_abs": max(x["maximum_absolute_difference"] for x in result["checks"]["parallel_vs_sequential"]["outputs"].values()),
                      "saved_stream_max_abs": max(x["maximum_absolute_difference"] for x in result["checks"]["streamed_vs_sequential"]["outputs"].values()),
                      "saved_cpu_gpu_diagnostic_max_abs": max(x["maximum_absolute_difference"] for x in result["cpu_vs_requested_device"]["outputs"].values()),
                      "external_wall_s": by_review[preset]["qualification_wall_s"],
                      "external_cpu_s": by_review[preset]["qualification_cpu_s"],
                      "gpu_peak_allocated_bytes": result["gpu_peak_allocated_bytes"]})
    integration = read(R + "direct_stem/reporting_v2/integration_result.json")
    check("reporting_v2:current_source_pin", integration["qualifier_sha256"] == source_pin("qualify.py"))
    check("reporting_v2:smoke_and_injected_failure_only", integration["model"] == "smoke"
          and integration["checks"]["full_scale_v1_rerun"] is False
          and all(v is True for k, v in integration["checks"].items() if k != "full_scale_v1_rerun"))
    return {"cases": cases, "version_differences": version_differences,
            "raw_parameter_or_forward_arrays_not_rehashed": True,
            "v2_integration_scope": integration}


def session_evidence():
    base = R + "direct_stem/local_session_v1/v1_2/"
    execution = read(base + "execution.json")
    items = [read(base + n + ".json") for n in ["baseline", "prefix", "resume"]]
    check("session:three_distinct_pids", len(set(x["pid"] for x in items)) == 3
          and execution["distinct_process_ids"] == [x["pid"] for x in items])
    check("session:exact_same_binding", all(x["binding"] == items[0]["binding"] for x in items)
          and execution["snapshot"]["binding"] == items[0]["binding"])
    check("session:cursor_and_snapshot_join", execution["snapshot"]["next_event_index"] == 3
          and items[1]["snapshot"] == items[2]["snapshot"] == execution["snapshot"])
    check("session:10_saved_identity_rejects", len(execution["identity_rejections"]) == 10
          and all(v is True for v in execution["identity_rejections"].values())
          and items[2]["identity_rejections"] == execution["identity_rejections"])
    replay = execution["replay"]
    check("session:10_saved_exact_outputs", replay["passed"] is True and len(replay["outputs"]) == 10
          and all(v["dtype_match"] is True and v["exact_bytes"] is True and v["max_abs"] == 0 for v in replay["outputs"].values()))
    check("session:all_phases_exit0", len(execution["phases"]) == 4 and all(x["exit_code"] == 0 for x in execution["phases"]))
    check("session:actual_controlled_scope", all(x["device"] == "cpu" and x["gradients"] is False and x["optimizer_steps"] == 0
          and x["input_sha256"] == execution["input_sha256"] and x["passed"] is True for x in items)
          and items[0]["binding"]["generation"] == 7 and items[0]["binding"]["head_edit"] is None)
    for name, pin in execution["verified_source_pins"].items():
        check("session:source_pin:" + name, source_pin(name) == pin)
    missing = []
    for name, pin in execution["source_pins"].items():
        path = CANON / D / name
        if path.is_file():
            check("session:wrapper_pin:" + name, sha(path.read_bytes()) == pin)
        else:
            missing.append({"path": name, "reported_sha256": pin, "body_read": False})
    return {"pids": execution["distinct_process_ids"], "snapshot": execution["snapshot"],
            "reported_exact_output_count": len(replay["outputs"]),
            "reported_identity_rejection_count": len(execution["identity_rejections"]),
            "external_wall_seconds": execution["orchestration_wall_seconds"],
            "external_cpu_seconds": execution["external_child_cpu_seconds"],
            "raw_npz_identity_only": [x["raw"] for x in items],
            "unfetched_test_sources": missing, "independent_npz_comparison_in_this_review": False}


def phase_evidence():
    profile_raw = (CANON / F / "hia_phase/profile.json").read_bytes()
    profile = json.loads(profile_raw)
    table = base64.b64decode(b"".join((CANON / F / "hia_phase/field_table.u64le.base64").read_bytes().split()), validate=True)
    elf = base64.b64decode(b"".join((CANON / R / "hia_phase/phase_step.so.base64").read_bytes().split()), validate=True)
    summary = read(R + "hia_phase/NATIVE_SUMMARY.json")
    build = read(R + "hia_phase/NATIVE_BUILD.json")
    evidence = read(R + "hia_phase/BUILD_EVIDENCE.json")
    evaluation = read(R + "hia_phase/EVALUATION_RECEIPT.json")
    measurements = read(R + "hia_phase/NATIVE_MEASUREMENTS.json")
    workload_raw = (CANON / F / "hia_phase/workload.json").read_bytes()
    workload = json.loads(workload_raw)
    core_raw = (CANON / F / "hia_phase/phase_step.core.json").read_bytes()
    core = json.loads(core_raw)
    q = 1 << 24
    check("phase:exact_table_bytes", len(table) == profile["table_bytes"] == 30960
          and sha(table) == profile["table_sha256"])
    words = struct.unpack("<" + "Q" * (len(table) // 8), table)
    check("phase:table_shape_and_range", len(words) == profile["position_points"] * profile["boundary_points"] * 2
          and all(0 <= x <= q for x in words))
    check("phase:elf_identity", len(elf) == 21912 == build["native_build"]["artifact_bytes"]
          and sha(elf) == summary["native_artifact"]["sha256"] == build["native_build"]["artifact_sha256"]
          and elf[:6] == b"\x7fELF\x02\x01")
    check("phase:raw_source_workload_identities", sha(core_raw) == evidence["source"]["result"]["artifact"]["sha256"]
          and sha(workload_raw) == evidence["workload"]["result"]["artifact"]["sha256"])
    check("phase:workload_exact_table", bytes.fromhex(workload["cases"][0]["arguments"][0]["bytes_hex"]) == table
          and workload["warmup_iterations"] == 0 and workload["repetitions"] == 1)
    function = core["functions"][0]
    check("phase:explicit_integer_borrowed_ABI", len(core["functions"]) == 1
          and [x["type"] for x in function["params"]] == ["readbuf", "mutbuf", "i64", "i64"]
          and function["returns"] == ["u32"] and function["effects"] == ["read", "write", "trap"]
          and build["signatures"]["phase_step"]["max_buffer_bytes"] == 1048576)
    check("phase:not_adopted_or_refinement", evaluation["adopted"] is False
          and evaluation["net_optimization_benefit_proved"] is False
          and summary["runtime_slot_changed"] is False and summary["independent_native_refinement_proved"] is False)
    check("phase:baseline_equals_candidate", evaluation["baseline_artifact"] == evaluation["candidate_artifact"]
          and measurements["outcome"] == "unchanged" and measurements["improvement_ratio"] == 0)
    check("phase:measurement_original_binding", sha((CANON / R / "hia_phase/NATIVE_MEASUREMENTS.json").read_bytes())
          == evaluation["measurements"]["sha256"])
    for i, obs in enumerate(measurements["observations"]):
        for side in ["baseline", "candidate"]:
            native, vm = obs[side + "_native"], obs[side + "_vm"]
            check("phase:workload:%d:%s:full_snapshot_parity" % (i, side), native["buffers"] == vm["buffers"]
                  and native["status"] == vm["status"])
            if i == 0:
                check("phase:workload:valid:" + side, native["status"] == "returned" and native["values"] == vm["values"] == [0])
            else:
                check("phase:workload:bad_table:" + side, native["status"] == "trapped" and native["returncode"] == -6)
    traces_raw = (CANON / R / "hia_phase/TRAJECTORIES.json").read_bytes()
    traces = json.loads(traces_raw)["trajectories"]
    qual = read(R + "hia_phase/LOCAL_TRAJECTORY_QUALIFICATION.json")
    check("phase:trajectory_original_binding", qual["trace_sha256"] == sha(traces_raw)
          and qual["native_sha256"] == sha(elf) and qual["profile_sha256"] == sha(profile_raw))
    check("phase:local_recorded_outcome", qual["passed"] is True and qual["tests"] == 4
          and qual["failures"] == qual["errors"] == 0 and qual["metrics"]["native_steps"] == 1792)
    check("phase:local_limitations", qual["universal_numeric_error_bound_proved"] is False
          and qual["independent_native_refinement_proved"] is False and qual["full_foundation_model_native"] is False)
    declared = {x["name"]: x for x in qual["metrics"]["trajectories"]}
    trace_summaries = []
    for trace in traces:
        name, steps = trace["name"], trace["steps"]
        check("trace:" + name + ":length", len(steps) == 256)
        maxima, residual, integer_residual = [0.0] * 3, 0.0, 0
        for i, step in enumerate(steps):
            w, u, physical = step["native_words"], step["control_words"], step["physical_state"]
            valid = (len(w) == 8 and len(u) == 2 and all(type(x) is int for x in w + u)
                     and len(physical) == 3 and all(type(x) in (int, float) and math.isfinite(x) for x in physical)
                     and all(abs(x) <= 32 * q for x in w[:2])
                     and profile["boundary_low_q24"] <= w[2] <= profile["boundary_high_q24"]
                     and abs(u[0]) <= 8 * q and profile["boundary_low_q24"] <= u[1] <= profile["boundary_high_q24"]
                     and w[3] == w[0] - w[2] and 0 <= w[4] <= q and 0 <= w[5] <= q
                     and abs(w[6]) <= 32 and w[7] == 32)
            check("trace:%s:%03d:saved_word_shape_domain_identity" % (name, i), valid)
            for j in range(3):
                maxima[j] = max(maxima[j], abs(w[j] / q - physical[j]))
            residual = max(residual, abs(step["physical_root_residual"]))
            integer_residual = max(integer_residual, abs(w[6]))
        m = declared[name]
        check("trace:" + name + ":saved_summary_arithmetic", maxima == [m["max_state_error"][key] for key in ["x", "v", "b"]]
              and residual == m["max_physical_root_residual"]
              and integer_residual == m["max_integer_equation_residual_units"]
              and [x / q for x in steps[-1]["native_words"][:3]] == m["final_native_state"]
              and steps[-1]["physical_state"] == m["final_physical_state"])
        trace_summaries.append({"name": name, "steps": len(steps), "max_abs_vs_saved_physical_state": maxima,
                                "max_abs_saved_physical_root_residual": residual,
                                "max_abs_saved_integer_residual": integer_residual})
    check("phase:all1792_saved_steps", len(traces) == 7 and sum(len(x["steps"]) for x in traces) == 1792)
    return {"profile": profile, "decoded_table_bytes": len(table), "decoded_table_sha256": sha(table),
            "decoded_elf_bytes": len(elf), "decoded_elf_sha256": sha(elf), "native_loaded": False,
            "core_function_count": len(core["functions"]), "core_block_count": len(function["blocks"]),
            "core_operation_count": sum(len(x["ops"]) for x in function["blocks"]),
            "opcode_inventory": dict(sorted(Counter(op["op"] for block in function["blocks"] for op in block["ops"]).items())),
            "observed_workload_cases": len(measurements["observations"]),
            "trajectory_summaries_recomputed_only_from_saved_words": trace_summaries,
            "new_physical_reference_computations": 0,
            "build_claims": build["native_build"]["claims"],
            "build_runtime_assumptions": build["native_build"]["runtime_assumptions"]}


def main():
    inv = inventory()
    event = event_evidence()
    session = session_evidence()
    phase = phase_evidence()
    result = {"schema": "runtime-hia.saved-main-evidence-review.v1", "passed": all(x["passed"] for x in CHECKS),
              "check_count": len(CHECKS), "failed_checks": [x for x in CHECKS if not x["passed"]],
              "scope": "Exact saved identities, complete JSON parsing, AST, arithmetic on saved metadata/words; no reproduction of candidate numerical tests.",
              "inventory": inv, "event": event, "session": session, "phase": phase,
              "candidate_imports": 0, "native_or_model_calls": 0, "Rust_or_CI_runs": 0,
              "H_calls": 0, "Git_writes": 0}
    checks_pin = create_json(ROOT / "SAVED_EVIDENCE_CHECKS.json", CHECKS)
    result["checks_original"] = checks_pin
    pin = create_json(ROOT / "SAVED_EVIDENCE_REVIEW.json", result)
    print(json.dumps({"passed": result["passed"], "checks": len(CHECKS), "failed_checks": result["failed_checks"],
                      "result": pin}, ensure_ascii=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
