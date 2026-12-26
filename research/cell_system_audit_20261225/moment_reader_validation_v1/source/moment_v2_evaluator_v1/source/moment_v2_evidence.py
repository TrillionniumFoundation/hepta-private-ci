"""Read-only admission of real failed V3 plus a successful independent final-Q24 verifier."""
from fractions import Fraction
import pathlib
from bindings import require, pinned, decode, integer

METHOD = "T1_schur_moment_ridge_v1"
FIT_SCOPE = "hepta.learn.T1-schur-moment-ridge.narrow.v1"
FIT_SOURCE_SHA = "6a5e333e62e7778ab55111d642679ab1e0fc435dea09db864c2b972cb12ce458"
VERIFY_SOURCE_SHA = "4321e1a5f9b345b811536b77d18007900d9fb2d26cd4f30f2705054843456996"
POST_RESULT_SHA = "a61b26a183312d598fafc888526b13c1d81fec05b2b72ad9ad043a67f6c0d1a0"
POST_CANDIDATE_SHA = "35e507b079dc8cbe9d6900b751569df44a4def1548b6414857cd729a1d968ad7"
VERIFICATION = "q24_diagonal_normal_bound_post_result_v1"
CONTRACT_SHA = "ab574bd19fe9a497800bec5aef4fef2af40208a36ed8fcfbf01217f192b042d2"
T1_INPUTS_SHA = "fa5baafd82c1d9cf763c4d96d85b69d68f373dfc95b72b9108afe75e93c8bcbd"
DIAGNOSTIC_SHA = "d4d854a69dd0f4234116055f8c5a35f4c02b26e8905a22b80b250150d96d1804"
FIT_MEMBERS = {
    "moment_entry.py", "moment_admission.py", "moment_fit.py", "moment_numeric.py", "moment_io.py",
    "references/dependency_guard.py", "METHOD_CONTRACT.json", "README.md",
    "EXECUTION_INPUTS_TEMPLATE.json", "GO_TEMPLATE.json", "SOURCE_BINDINGS.json",
}
FIT_BUDGET = {
    "wall_seconds": 180, "cpu_seconds": 120, "address_space_bytes": 2 * 1024 ** 3,
    "single_output_bytes": 8 * 1024 ** 2, "artifact_output_limit_bytes": 31 * 1024 ** 2,
    "outer_log_hard_cap_enforced": False, "outer_log_cost_mode": "ACTUAL_TERMINAL_OBSERVATION",
    "max_solver_calls": 1, "max_Reader_calls": 0, "max_hia_f0_calls": 0,
    "max_V1_label_reads": 0, "max_E_reads": 0, "automatic_retries": 0,
}


def document(pin, limit=8 * 1048576):
    return decode(pinned(pin, limit))


def _ratio(value):
    n, d = value["numerator_hex"], value["denominator_hex"]
    require(type(n) is type(d) is str and len(n) <= 8 * 1048576 and len(d) <= 8 * 1048576,
            "bounded retained exact rational")
    numerator, denominator = int(n, 16), int(d, 16)
    require(denominator > 0, "positive retained denominator")
    result = Fraction(numerator, denominator)
    require(result.numerator == numerator and result.denominator == denominator,
            "canonical retained exact rational")
    return result


def _source(pin):
    require(pin["bytes"] == 2034 and pin["sha256"] == FIT_SOURCE_SHA,
            "only the reviewed V3 raw-first/fatal-writer implementation")
    manifest = document(pin, 65536)
    root = pathlib.Path(pin["path"]).parent
    require(pathlib.Path(pin["path"]) == root / "SOURCE_MANIFEST.json"
            and manifest["schema"] == "hepta.learn.T1-moment-sources.v1"
            and manifest["method"] == METHOD and manifest["implementation_revision"] == 3
            and len(manifest["files"]) == len(FIT_MEMBERS)
            and {row["path"] for row in manifest["files"]} == FIT_MEMBERS,
            "complete actually used independent fit source closure")
    for row in manifest["files"]:
        pinned({"path": str(root / row["path"]), "bytes": row["bytes"], "sha256": row["sha256"]}, 8 * 1048576)
    return root


def _terminal(config, result, start, fit_config, fit_go, source_root):
    pins = config["moment_terminal"]
    require(type(pins) is dict and set(pins) == {"request", "exit", "witness", "stdout", "stderr"},
            "real moment request/terminal/witness and complete original logs required")
    request, terminal, witness = (document(pins[k], 65536) for k in ("request", "exit", "witness"))
    root = pathlib.Path(pins["exit"]["path"]).parent
    require(root.parent == pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs")
            and all(pathlib.Path(pins[k]["path"]) == root / filename for k, filename in
                    (("request", "request.json"), ("exit", "exit.json"), ("witness", "exit.witness.json"),
                     ("stdout", "stdout.log"), ("stderr", "stderr.log")))
            and request["job_dir"] == str(root)
            and request["job_id"] == terminal["job_id"] == witness["job_id"] == root.name
            and request["launch_nonce"] == terminal["launch_nonce"] == witness["launch_nonce"]
            and witness["exit_sha256"] == pins["exit"]["sha256"]
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1
            and terminal["exit_code"] == 0 and terminal["cancelled"] is terminal["timed_out"] is False
            and terminal["output_complete"] is terminal["output_durable"] is True,
            "actual completed durable moment process; no reconstructed success")
    require(terminal["log_errors"] == {"stdout": None, "stderr": None}
            and terminal["log_synced"] == {"stdout": True, "stderr": True}
            and terminal["log_truncated"] == {"stdout": False, "stderr": False},
            "full untruncated observed moment logs")
    for stream in ("stdout", "stderr"):
        pinned(pins[stream], 8 * 1048576)
        require(terminal["log_bytes"][stream]["seen"] == terminal["log_bytes"][stream]["stored"]
                == pins[stream]["bytes"], "actual outer log bytes are separately charged")
    require(request["executable"] == config["python"]["path"]
            and request["args"] == ["-I", "-B", str(source_root / "moment_entry.py"),
                "--inputs", start["execution_inputs"]["path"],
                "--inputs-sha256", start["execution_inputs"]["sha256"],
                "--go", start["execution_go"]["path"], "--go-sha256", start["execution_go"]["sha256"],
                "--manifest", result["source_manifest"]["path"],
                "--manifest-sha256", FIT_SOURCE_SHA]
            and request["timeout_seconds"] == 180
            and request["memory_max_bytes"] == 2 * 1024 ** 3 and request["cpu_quota_percent"] == 100,
            "real fit invocation of exactly this source, input, GO and bounded process")
    require(fit_config["source_manifest"] == result["source_manifest"]
            and fit_go["source_manifest_sha256"] == FIT_SOURCE_SHA,
            "actual request and admitted source agree")
    return root


def admit_moment(config, original_fit_inputs, parent_document, candidate_document):
    result = document(config["moment_result"])
    output = pathlib.Path(config["moment_result"]["path"]).parent
    require(pathlib.Path(config["moment_result"]["path"]) == output / "MOMENT_RUN_RESULT.json"
            and result["schema"] == "hepta.learn.T1-moment-run-result.v1"
            and result["method"] == METHOD and result["scope"] == FIT_SCOPE
            and result["implementation_revision"] == 3
            and result["status"] == "FAILED_NO_CANDIDATE"
            and result["candidate"] is None
            and config["moment_result"]["sha256"]
                == "d883427c94a76b957311c1bdbe87e43a82cd78228a8b01ae10ef7a925fd0dc4e"
            and result["original_parent"] == config["parent"]
            and result["original_profile"] == config["profile"]
            and result["original_T1_inputs"] == original_fit_inputs
            and original_fit_inputs["sha256"] == T1_INPUTS_SHA,
            "real failed V3 is preserved and independently linked to the new verification")
    require(result["actual_counts"] == {"solver_attempts": 1, "solver_returns": 1,
                "Reader": 0, "hia_f0": 0, "V1_label_reads": 0, "E_reads": 0}
            and result["prior_V1_was_seen_before_method_proposal"] is True
            and result["new_generalization_established"] is result["V2_evaluation_performed"] is False
            and result["owner_selection_attempted"] is result["selected_next_use_performed"] is False
            and result["old_results_or_profile_modified"] is result["is_original_fixed_A4_method"] is False
            and result["full_original_study_closed"] is result["adoption_authority"] is False,
            "one new fit with no selection, held-out access or old formal-chain claim")
    source = _source(result["source_manifest"])
    expected_paths = {
        "start": "MOMENT_RUN_START.json", "solver_reservation": "SOLVER_RESERVATION.json",
        "original_fit_result": "ORIGINAL_MOMENT_FIT_RESULT.json",
        "actual_solver_inputs": "ACTUAL_SOLVER_INPUTS.json",
        "actual_raw_solver_return": "ORIGINAL_SOLVER_RETURN.json",
        "actual_dependency_activation": "ACTUAL_DEPENDENCIES_BEFORE.json",
        "actual_dependencies_after": "ACTUAL_DEPENDENCIES_AFTER.json",
        "actual_original_read_inventory": "ORIGINAL_READ_INVENTORY.json",
    }
    originals = {}
    for key, filename in expected_paths.items():
        require(pathlib.Path(result[key]["path"]) == output / filename,
                "literal original moment output location: " + key)
        originals[key] = document(result[key])
    start = originals["start"]
    fit_config, fit_go = (document(start[k], 65536) for k in ("execution_inputs", "execution_go"))
    require(start["schema"] == "hepta.learn.T1-moment-run-start.v1"
            and start["method"] == METHOD and start["scope"] == FIT_SCOPE
            and start["budget"] == FIT_BUDGET == fit_config["budget"] == fit_go["budget"]
            and start["source_manifest"] == result["source_manifest"]
            and start["original_T1_fit_inputs"] == original_fit_inputs
            and start["original_parent"] == config["parent"]
            and start["original_profile"] == config["profile"]
            and start["original_profile_lease_extended"] is False
            and fit_config["schema"] == "hepta.learn.T1-moment-inputs.v1"
            and fit_config["method"] == METHOD and fit_config["scope"] == FIT_SCOPE
            and fit_config["output_directory"] == str(output)
            and fit_config["diagnostic_result"] == start["diagnostic_result"]
            and start["diagnostic_result"]["sha256"] == DIAGNOSTIC_SHA
            and fit_go["schema"] == "hepta.learn.T1-moment-go.v1"
            and fit_go["method"] == METHOD and fit_go["scope"] == FIT_SCOPE
            and fit_go["status"] == "GO" and fit_go["stage"] == "fit_retained_T1_moment_scaled_ridge_only"
            and fit_go["execution_inputs_sha256"] == start["execution_inputs"]["sha256"]
            and fit_go["method_contract_sha256"] == CONTRACT_SHA
            and fit_go["old_formal_study_close_authorized"] is fit_go["adoption_authority"] is False,
            "original prospective method control, budget and real GO")
    require(result["method_contract"] == start["method_contract"]
            and result["method_contract"]["sha256"] == CONTRACT_SHA
            and pathlib.Path(result["method_contract"]["path"]) == source / "METHOD_CONTRACT.json",
            "same unchanged mathematical method and numerical gate")
    document(result["method_contract"], 65536)
    document(start["diagnostic_result"])
    reservation = originals["solver_reservation"]
    require(reservation["method"] == METHOD and reservation["status"] == "RESERVED_NOT_STARTED"
            and reservation["maximum_calls"] == 1 and reservation["automatic_retries"] == 0
            and reservation["start"] == result["start"]
            and reservation["original_fit_inputs"] == original_fit_inputs
            and reservation["original_parent"] == config["parent"]
            and reservation["dependency_activation"] == result["actual_dependency_activation"],
            "same prospective single solver reservation")
    actual_input, raw, fit = (originals[k] for k in
                             ("actual_solver_inputs", "actual_raw_solver_return", "original_fit_result"))
    for value in (actual_input, raw):
        require(value["method"] == METHOD and value["source_manifest"] == result["source_manifest"]
                and value["execution_inputs"] == start["execution_inputs"]
                and value["execution_go"] == start["execution_go"]
                and value["solver_reservation"] == result["solver_reservation"],
                "durable actual input/raw receipts bind original method, source, GO and reservation")
    require(actual_input["schema"] == "hepta.learn.T1-moment-actual-solver-inputs.v1"
            and actual_input["status"] == "DURABLE_BEFORE_SOLVER_CALL"
            and actual_input["solver_calls_completed"] == 0
            and actual_input["original_T1_fit_inputs"] == original_fit_inputs
            and actual_input["original_parent"] == config["parent"]
            and actual_input["actual_dependency_activation"] == result["actual_dependency_activation"]
            and raw["schema"] == "hepta.learn.T1-moment-raw-solver-return.v1"
            and raw["status"] == "RAW_RETURN_BEFORE_NUMERIC_GATES"
            and raw["actual_solver_inputs"] == result["actual_solver_inputs"]
            and raw["solver_attempts"] == raw["solver_returns"] == 1
            and raw["numeric_admission_has_run"] is raw["exact_Fraction_bounds_have_run"] is False,
            "actual raw-first V3 interface completed without the fatal write path")
    require(fit["schema"] == "hepta.learn.T1-moment-scaled-fit.v1"
            and fit["method"] == METHOD and fit["status"] == result["status"]
            and fit["solver_attempts"] == fit["solver_returns"] == 1 and fit["automatic_retries"] == 0
            and fit["durable_actual_solver_inputs"] == result["actual_solver_inputs"]
            and fit["durable_raw_solver_return"] == result["actual_raw_solver_return"]
            and fit["original_raw_solver_result"] == raw["original_raw_solver_result"]
            and fit["scale"] == actual_input["scale"]
            and fit["fixed_parent_q24"] == actual_input["fixed_parent_q24"]
                == parent_document["value_q24"] + parent_document["local_q24"] + [parent_document["bias_q24"]]
            and fit["targets"] == actual_input["targets"], "same complete original fit and source parent")
    for key in ("actual_binary64_top_design_hex", "actual_binary64_top_response_hex",
                "intended_diagonal_float64_hex", "actual_binary64_ridge_scale_hex",
                "actual_binary64_ridge_response_hex", "solver_arguments"):
        require(fit[key] == actual_input[key], "same actual solver input field: " + key)
    old_bounds = fit["exact_intended_objective_bounds"]
    require(old_bounds["schema"] == "hepta.learn.diagonal-ridge-exact-bounds.v1"
            and old_bounds["method"] == METHOD and old_bounds["q24_gap_gate_passed"] is False
            and _ratio(old_bounds["q24_gap_gate_max"]) == Fraction(1, 1 << 30)
            and _ratio(old_bounds["q24_gap_upper_bound"]) > Fraction(1, 1 << 30)
            and fit["theta_q24"] is None
            and fit["raw_primal_violation_float_diagnostic"] <= 1e-12
            and fit["raw_cost_consistent_with_recorded_fun_1e_minus_12"] is True
            and fit["actual_augmented_binary64_diagnostics"]["raw_fun_consistency_within_1e_minus_12"] is True,
            "original loose final-gap rejection and its retained successful raw are unchanged")
    cost = result["new_process_cost_before_terminal_serialization"]
    require(cost["outer_log_hard_cap_enforced"] is False
            and cost["outer_log_cost_mode"] == "ACTUAL_TERMINAL_OBSERVATION"
            and cost["missing_or_truncated_outer_cost_is_not_closed"] is True,
            "honest artifact hard limit and separately observed outer costs")
    job = _terminal(config, result, start, fit_config, fit_go, source)
    post = _post_result(config, result, parent_document, candidate_document)
    return {"result": result, "start": start, "output": post["output"], "source": post["source"],
            "job": post["job"], "protected_roots": [output, source],
            "control_roots": [pathlib.Path(start[k]["path"]).parent for k in
                              ("execution_inputs", "execution_go")] + post["control_roots"]}


def _post_result(config, original_fit, parent_document, candidate_document):
    pin = config["post_result_verification"]
    require(pin["sha256"] == POST_RESULT_SHA and pin["bytes"] == 5287
            and config["candidate"]["sha256"] == POST_CANDIDATE_SHA
            and config["candidate"]["bytes"] == 1151, "the actually completed single post-result candidate only")
    post = document(pin)
    root = pathlib.Path(pin["path"]).parent
    require(pathlib.Path(pin["path"]) == root / "Q24_POST_RESULT.json"
            and post["schema"] == "hepta.learn.moment-q24-result.v1"
            and post["status"] == "POST_RESULT_NUMERIC_CANDIDATE_ONLY"
            and post["method"] == METHOD and post["verification"] == VERIFICATION
            and post["scope"] == "hepta.learn.T1-moment-q24-post-result.narrow.v1"
            and post["original_failed_result"] == config["moment_result"]
            and post["original_fit_status_unchanged"] == "FAILED_NO_CANDIDATE"
            and post["original_fit_result"] == original_fit["original_fit_result"]
            and post["original_solver_inputs"] == original_fit["actual_solver_inputs"]
            and post["original_solver_return"] == original_fit["actual_raw_solver_return"]
            and post["original_parent"] == config["parent"] and post["original_profile"] == config["profile"]
            and post["original_T1_inputs"] == original_fit["original_T1_inputs"]
            and post["original_terminal"] == config["moment_terminal"]
            and post["candidate"] == config["candidate"] and post["error"] is None
            and post["new_counts"] == {"solver": 0, "Reader": 0, "native": 0, "V1_V2_E_payload_reads": 0}
            and post["original_results_or_profile_modified"] is post["new_solver_or_training_run"] is False
            and post["V2_evaluation_performed"] is post["selection_or_next_use_performed"] is False
            and post["StudyChain_generation_closed"] is post["adoption_authority"] is False,
            "real independent final-q24 admission, never a reclassified V3 success")
    source = pathlib.Path(post["source_manifest"]["path"]).parent
    require(post["source_manifest"]["sha256"] == VERIFY_SOURCE_SHA
            and post["source_manifest"]["bytes"] == 1808, "frozen independent q24 checker identity")
    manifest = document(post["source_manifest"], 65536)
    expected = {"q24_entry.py", "q24_admission.py", "q24_numeric.py", "q24_io.py", "METHOD_CONTRACT.json",
                "VERIFICATION_CONTRACT.json", "SOURCE_BINDINGS.json", "GO_TEMPLATE.json",
                "EXECUTION_INPUTS_TEMPLATE.json", "README.md", "DERIVATION.md"}
    require(manifest["schema"] == "hepta.learn.moment-q24-sources.v1"
            and manifest["verification"] == VERIFICATION and len(manifest["files"]) == len(expected)
            and {row["path"] for row in manifest["files"]} == expected, "all actual cold checker sources")
    for row in manifest["files"]:
        pinned({"path": str(source / row["path"]), "bytes": row["bytes"], "sha256": row["sha256"]}, 8 * 1048576)
    require(pathlib.Path(post["start"]["path"]) == root / "Q24_POST_RESULT_START.json"
            and pathlib.Path(post["optimality_bounds"]["path"]) == root / "FINAL_Q24_OPTIMALITY_BOUNDS.json"
            and pathlib.Path(config["candidate"]["path"]) == root / "POST_RESULT_CANDIDATE.head.json",
            "actual original post-result file locations")
    start = document(post["start"], 65536)
    inputs, go = (document(start[k], 65536) for k in ("execution_inputs", "execution_go"))
    contract = document(post["verification_contract"], 65536)
    require(post["verification_contract"] == start["verification_contract"] == inputs["verification_contract"]
            and post["verification_contract"]["sha256"]
                == "5789d6865c82658c622035a43b99de8275e43d606aa56b0612931c05e1c26c67"
            and post["budget"] == start["budget"] == inputs["budget"] == go["budget"] == contract["budget"]
            and inputs["source_manifest"] == start["source_manifest"] == post["source_manifest"]
            and inputs["originals"]["result"] == config["moment_result"]
            and inputs["original_terminal"] == config["moment_terminal"]
            and inputs["output_directory"] == str(root)
            and go["schema"] == "hepta.learn.moment-q24-go.v1" and go["status"] == "GO"
            and go["stage"] == "cold_verify_original_final_q24_only"
            and go["verification"] == VERIFICATION and go["method"] == METHOD
            and go["execution_inputs_sha256"] == start["execution_inputs"]["sha256"]
            and go["source_manifest_sha256"] == VERIFY_SOURCE_SHA
            and go["verification_contract_sha256"] == post["verification_contract"]["sha256"]
            and go["original_result_sha256"] == config["moment_result"]["sha256"]
            and go["old_result_reclassification_authorized"] is go["new_solver_authorized"]
                is go["validation_or_adoption_authorized"] is False,
            "separate actual post-result control and unchanged threshold")
    bounds = document(post["optimality_bounds"])
    require(bounds["schema"] == "hepta.learn.moment-q24-diagonal-bounds.v1"
            and bounds["method"] == METHOD and bounds["verification"] == VERIFICATION
            and bounds["original_fit_status_unchanged"] == "FAILED_NO_CANDIDATE"
            and bounds["q24_gap_gate_passed"] is True
            and _ratio(bounds["fixed_gap_gate_max"]) == Fraction(1, 1 << 30)
            and 0 <= _ratio(bounds["exact_gap_upper_bound"]) <= Fraction(1, 1 << 30)
            and bounds["new_solver_calls"] == bounds["new_Reader_calls"] == bounds["new_native_calls"] == 0,
            "actual retained exact final-q24 diagonal bound passes the fixed gate")
    theta = bounds["theta_q24"]
    require(type(theta) is list and len(theta) == 25, "complete admitted Q24 vector")
    for index, value in enumerate(theta):
        integer(value, -(1 << 24) if index < 24 else 1 << 22,
                (1 << 24) if index < 24 else 3 << 22, "original candidate box")
    expected_head = dict(parent_document)
    expected_head.update(value_q24=theta[:12], local_q24=theta[12:24], bias_q24=theta[24])
    require(document(config["candidate"], 65536) == candidate_document == expected_head,
            "whole actual new candidate differs only in the admitted original plastic coordinates")
    pinned(post["original_read_inventory"], 8 * 1048576)
    job = _post_terminal(config, post, start, source)
    return {"source": source, "output": root, "job": job,
            "control_roots": [pathlib.Path(start[k]["path"]).parent for k in
                              ("execution_inputs", "execution_go")]}


def _post_terminal(config, post, start, source):
    pins = config["post_result_terminal"]
    require(set(pins) == {"request", "exit", "witness", "stdout", "stderr"}, "all actual post-result terminal/log pins")
    request, terminal, witness = (document(pins[k], 65536) for k in ("request", "exit", "witness"))
    job = pathlib.Path(pins["exit"]["path"]).parent
    require(job.parent == pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs")
            and request["job_dir"] == str(job)
            and request["job_id"] == terminal["job_id"] == witness["job_id"] == job.name
            and request["launch_nonce"] == terminal["launch_nonce"] == witness["launch_nonce"]
            and witness["exit_sha256"] == pins["exit"]["sha256"]
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1
            and terminal["exit_code"] == 0 and terminal["output_complete"] is terminal["output_durable"] is True
            and terminal["cancelled"] is terminal["timed_out"] is False
            and terminal["log_errors"] == {"stdout": None, "stderr": None}
            and terminal["log_synced"] == {"stdout": True, "stderr": True}
            and terminal["log_truncated"] == {"stdout": False, "stderr": False},
            "actual durable completed cold verifier and full original logs")
    for key, filename in (("request", "request.json"), ("exit", "exit.json"), ("witness", "exit.witness.json"),
                          ("stdout", "stdout.log"), ("stderr", "stderr.log")):
        require(pathlib.Path(pins[key]["path"]) == job / filename, "literal original job output")
    for stream in ("stdout", "stderr"):
        pinned(pins[stream], 8 * 1048576)
        require(terminal["log_bytes"][stream]["seen"] == terminal["log_bytes"][stream]["stored"]
                == pins[stream]["bytes"], "full original outer cost")
    require(request["executable"] == config["python"]["path"]
            and request["args"] == ["-I", "-S", "-B", str(source / "q24_entry.py"),
                "--inputs", start["execution_inputs"]["path"], "--inputs-sha256", start["execution_inputs"]["sha256"],
                "--go", start["execution_go"]["path"], "--go-sha256", start["execution_go"]["sha256"],
                "--manifest", post["source_manifest"]["path"], "--manifest-sha256", VERIFY_SOURCE_SHA]
            and request["timeout_seconds"] == 180 and request["memory_max_bytes"] == 2 * 1024 ** 3
            and request["cpu_quota_percent"] == 100, "real separately budgeted no-solver cold invocation")
    return job
