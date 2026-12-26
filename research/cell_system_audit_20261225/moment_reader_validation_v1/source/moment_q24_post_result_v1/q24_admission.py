"""New cold scope over fixed actual failed-V3 originals; no historical GO reuse."""
import os
import pathlib
import time

METHOD = "T1_schur_moment_ridge_v1"
VERIFICATION = "q24_diagonal_normal_bound_post_result_v1"
SCOPE = "hepta.learn.T1-moment-q24-post-result.narrow.v1"
FIT_SOURCE_SHA = "6a5e333e62e7778ab55111d642679ab1e0fc435dea09db864c2b972cb12ce458"
FIT_RESULT_SHA = "d883427c94a76b957311c1bdbe87e43a82cd78228a8b01ae10ef7a925fd0dc4e"
METHOD_SHA = "ab574bd19fe9a497800bec5aef4fef2af40208a36ed8fcfbf01217f192b042d2"
BUDGET = {
    "wall_seconds": 180, "cpu_seconds": 120, "address_space_bytes": 2 * 1024 ** 3,
    "single_output_bytes": 8 * 1024 ** 2, "artifact_output_limit_bytes": 31 * 1024 ** 2,
    "outer_log_hard_cap_enforced": False, "outer_log_cost_mode": "ACTUAL_TERMINAL_OBSERVATION",
    "max_solver_calls": 0, "max_Reader_calls": 0, "max_native_calls": 0,
    "max_V1_V2_E_payload_reads": 0, "automatic_retries": 0,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _old_source(io, pin):
    require(pin["bytes"] == 2034 and pin["sha256"] == FIT_SOURCE_SHA, "actual V3 source manifest")
    manifest, root = io.document(pin, 65536), pathlib.Path(pin["path"]).parent
    expected = {"moment_entry.py", "moment_admission.py", "moment_fit.py", "moment_numeric.py", "moment_io.py",
                "METHOD_CONTRACT.json", "README.md", "SOURCE_BINDINGS.json", "GO_TEMPLATE.json",
                "EXECUTION_INPUTS_TEMPLATE.json", "references/dependency_guard.py"}
    require(manifest["schema"] == "hepta.learn.T1-moment-sources.v1"
            and manifest["method"] == METHOD and manifest["implementation_revision"] == 3
            and len(manifest["files"]) == len(expected)
            and {v["path"] for v in manifest["files"]} == expected, "all original fit sources")
    for row in manifest["files"]:
        io.pinned({"path": str(root / row["path"]), "bytes": row["bytes"], "sha256": row["sha256"]})
    return root


def _terminal(io, pins, original, docs, source):
    require(set(pins) == {"request", "exit", "witness", "stdout", "stderr"}, "complete real outer pins")
    request, terminal, witness = (io.document(pins[k], 65536) for k in ("request", "exit", "witness"))
    job = pathlib.Path(pins["exit"]["path"]).parent
    require(job == pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac561410-d253-24be7")
            and request["job_dir"] == str(job)
            and request["job_id"] == terminal["job_id"] == witness["job_id"] == job.name
            and request["launch_nonce"] == terminal["launch_nonce"] == witness["launch_nonce"]
            and witness["exit_sha256"] == pins["exit"]["sha256"]
            and terminal["exit_code"] == 0 and terminal["cancelled"] is terminal["timed_out"] is False
            and terminal["output_complete"] is terminal["output_durable"] is True
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1,
            "real fit process completed durably; scientific failure remains separate")
    require(terminal["log_errors"] == {"stdout": None, "stderr": None}
            and terminal["log_synced"] == {"stdout": True, "stderr": True}
            and terminal["log_truncated"] == {"stdout": False, "stderr": False}, "complete fit logs")
    for stream in ("stdout", "stderr"):
        require(pathlib.Path(pins[stream]["path"]) == job / (stream + ".log"), "original log location")
        io.pinned(pins[stream])
        require(terminal["log_bytes"][stream]["seen"] == terminal["log_bytes"][stream]["stored"]
                == pins[stream]["bytes"], "actual complete prior outer cost")
    require(request["args"] == ["-I", "-B", str(source / "moment_entry.py"),
                "--inputs", original["execution_inputs"]["path"],
                "--inputs-sha256", original["execution_inputs"]["sha256"],
                "--go", original["execution_go"]["path"], "--go-sha256", original["execution_go"]["sha256"],
                "--manifest", original["source_manifest"]["path"], "--manifest-sha256", FIT_SOURCE_SHA]
            and request["executable"] == os.readlink("/proc/self/exe")
            and request["timeout_seconds"] == 180 and request["cpu_quota_percent"] == 100
            and request["memory_max_bytes"] == 2 * 1024 ** 3, "same actual original bounded fit invocation")
    return job


def admit(io, package, config_pin, go_pin, manifest_pin):
    config, go = io.document(config_pin, 65536), io.document(go_pin, 65536)
    bindings = io.decode(io.read(package / "SOURCE_BINDINGS.json", 65536))
    require(config["schema"] == "hepta.learn.moment-q24-inputs.v1" and config["method"] == METHOD
            and config["verification"] == VERIFICATION and config["scope"] == SCOPE
            and config["source_manifest"] == manifest_pin and config["budget"] == BUDGET
            and config["originals"] == bindings["originals"]
            and config["original_terminal"] == bindings["original_terminal"], "exact new cold input and old originals")
    require(go["schema"] == "hepta.learn.moment-q24-go.v1" and go["status"] == "GO"
            and go["stage"] == "cold_verify_original_final_q24_only"
            and go["method"] == METHOD and go["verification"] == VERIFICATION and go["scope"] == SCOPE
            and go["execution_inputs_sha256"] == config_pin["sha256"]
            and go["source_manifest_sha256"] == manifest_pin["sha256"]
            and go["verification_contract_sha256"] == config["verification_contract"]["sha256"]
            and go["original_result_sha256"] == FIT_RESULT_SHA and go["budget"] == BUDGET
            and go["old_result_reclassification_authorized"] is False
            and go["new_solver_authorized"] is go["validation_or_adoption_authorized"] is False,
            "new explicit post-result numerical GO only")
    contract = io.document(config["verification_contract"], 65536)
    require(pathlib.Path(config["verification_contract"]["path"]) == package / "VERIFICATION_CONTRACT.json"
            and contract["method"] == METHOD and contract["verification"] == VERIFICATION
            and contract["scope"] == SCOPE and contract["budget"] == BUDGET
            and contract["original_result_sha256"] == FIT_RESULT_SHA
            and contract["fixed_gap_gate"] == {"numerator": 1, "denominator": 1 << 30},
            "separate frozen verification method, threshold and actual failed result")
    original = config["originals"]
    require(original["result"]["sha256"] == FIT_RESULT_SHA and original["result"]["bytes"] == 4127,
            "one fixed actual failed scientific result")
    docs = {name: io.document(pin) for name, pin in original.items()}
    result, fit, start = (docs[k] for k in ("result", "original_fit_result", "start"))
    require(result["schema"] == "hepta.learn.T1-moment-run-result.v1"
            and result["method"] == METHOD and result["implementation_revision"] == 3
            and result["status"] == fit["status"] == "FAILED_NO_CANDIDATE"
            and result["candidate"] is fit["theta_q24"] is None
            and result["actual_counts"] == {"solver_attempts": 1, "solver_returns": 1,
                 "Reader": 0, "hia_f0": 0, "V1_label_reads": 0, "E_reads": 0}
            and fit["reason"] == "new diagonal-ridge exact Q24 gap exceeds fixed 2^-30 gate",
            "retain actual old numeric failure and original one-solve counts")
    for key in ("start", "source_manifest", "method_contract", "solver_reservation", "original_fit_result",
                "actual_solver_inputs", "actual_raw_solver_return", "actual_dependency_activation",
                "actual_dependencies_after", "actual_original_read_inventory", "original_T1_inputs",
                "original_parent", "original_profile"):
        require(result[key] == original[key], "literal original result linkage: " + key)
    require(start["execution_inputs"] == original["execution_inputs"]
            and start["execution_go"] == original["execution_go"]
            and start["source_manifest"] == original["source_manifest"]
            and start["original_T1_fit_inputs"] == original["original_T1_inputs"]
            and start["original_parent"] == original["original_parent"]
            and start["diagnostic_result"] == original["diagnostic_result"], "same original admitted provenance")
    oldconfig, oldgo = docs["execution_inputs"], docs["execution_go"]
    require(oldconfig["method"] == oldgo["method"] == METHOD
            and oldgo["status"] == "GO" and oldgo["stage"] == "fit_retained_T1_moment_scaled_ridge_only"
            and oldgo["execution_inputs_sha256"] == original["execution_inputs"]["sha256"]
            and oldgo["source_manifest_sha256"] == FIT_SOURCE_SHA
            and oldconfig["source_manifest"] == original["source_manifest"]
            and start["budget"] == oldconfig["budget"] == oldgo["budget"]
            and start["original_profile_lease_extended"] is False, "old authorization is historical only")
    source = _old_source(io, original["source_manifest"])
    job = _terminal(io, config["original_terminal"], original, docs, source)
    io.pinned(bindings["original_python"], 128 * 1048576)
    require(bindings["original_python"]["path"] == os.readlink("/proc/self/exe"), "same actual original Python")
    raw, actual = docs["actual_raw_solver_return"], docs["actual_solver_inputs"]
    require(raw["actual_solver_inputs"] == fit["durable_actual_solver_inputs"] == original["actual_solver_inputs"]
            and fit["durable_raw_solver_return"] == original["actual_raw_solver_return"]
            and raw["status"] == "RAW_RETURN_BEFORE_NUMERIC_GATES"
            and actual["status"] == "DURABLE_BEFORE_SOLVER_CALL"
            and raw["numeric_admission_has_run"] is raw["exact_Fraction_bounds_have_run"] is False
            and raw["solver_attempts"] == raw["solver_returns"] == 1
            and actual["solver_calls_completed"] == 0, "real original input/raw persisted before original gates")
    for value in (raw, actual):
        require(value["method"] == METHOD and value["source_manifest"] == original["source_manifest"]
                and value["execution_inputs"] == original["execution_inputs"]
                and value["execution_go"] == original["execution_go"]
                and value["solver_reservation"] == original["solver_reservation"], "same input/raw authority lineage")
    require(actual["original_T1_fit_inputs"] == original["original_T1_inputs"]
            and actual["original_parent"] == original["original_parent"]
            and actual["actual_dependency_activation"] == original["actual_dependency_activation"]
            and docs["original_T1_inputs"]["generation_parent"] == original["original_parent"]
            and docs["original_T1_inputs"]["training_Reader_calls"] == 0
            and docs["diagnostic_result"]["status"] == "ALL_RETAINED_T1_WEIGHT_IDENTITIES_MATCH",
            "same fixed T1 affine features and original parent")
    profile = docs["original_profile"]
    now = time.time_ns() // 1000000
    require(profile["owner_valid_from_unix_ms"] <= now
            and now + 1000 * BUDGET["wall_seconds"] <= profile["owner_expires_unix_ms"],
            "unmodified original profile lease covers the new cold budget")
    require(original["method_contract"]["sha256"] == METHOD_SHA
            and io.read(package / "METHOD_CONTRACT.json", 65536) == io.pinned(original["method_contract"], 65536),
            "same mathematical method; numerical verification version is separately declared")
    output = io.checked_path(config["output_directory"])
    protected = [package, pathlib.Path(config_pin["path"]).parent, pathlib.Path(go_pin["path"]).parent,
                 source, job.parent, *[pathlib.Path(pin["path"]).parent for pin in original.values()],
                 pathlib.Path("/usr"), pathlib.Path("/etc"), pathlib.Path("/proc"),
                 pathlib.Path("/dev"), pathlib.Path("/sys")]
    require(not output.exists() and output.parent.is_dir()
            and all(not output.is_relative_to(p) and not p.is_relative_to(output) for p in protected),
            "one fresh output outside all preserved originals/source/control roots")
    return {"config": config, "go": go, "originals": original, "documents": docs, "output": output,
            "original_source": source, "original_job": job}
