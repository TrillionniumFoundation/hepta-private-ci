"""New explicit moment/V2 GO, actual failed V3 plus new post-result candidate closure, unchanged qualified Reader ABI."""
import pathlib
from bindings import require, pin, pinned, decode, token, PROTOCOL, MAX_ACTIVE_NS
from science_gate import admit_sources
from bounded_bvls_gate import admit as admit_original, COPIED_FIELDS
from storage_contract import qualified_a2
from head_artifacts import checked_profile, validate_document
from moment_v2_evidence import admit_moment, METHOD, FIT_SOURCE_SHA, VERIFY_SOURCE_SHA, VERIFICATION

SEED = 20261223101
UNIT = "box_lsq:" + str(SEED)
RESULT_SHA = "135bd52ef0054d13e1bf28fe0766ca440589da23d32ede10804c54e320562abe"
INPUTS_SHA = "325bb15f95dcd418330e954f3c6b3a9780213679f38cce8eafe35644fe8f6be0"
SOURCE_SHA = "9f1f53c1d7c5408509d208321768b1ba092a70b5371fb62872338f3b2169ae6e"
COLD_SOURCE_SHA = "cfaafd4daaac0d90ab53e3128058dddd2fc0028257485e5c0f8627050ee5d186"
ADDED = {"source/moment_v2_gate.py", "source/moment_v2_entry.py",
         "source/moment_v2_access.py", "source/moment_v2_runtime.py", "source/moment_v2_evidence.py"}
SCOPE = {
    "method": METHOD, "fit_implementation_manifest_sha256": FIT_SOURCE_SHA,
    "post_result_verification": VERIFICATION, "post_result_manifest_sha256": VERIFY_SOURCE_SHA,
    "seed": SEED, "a2_learning_generation_field": 2, "new_formal_training_generations": 0,
    "existing_new_method_candidates": 1, "role": "V2", "role_rows": 151,
    "chunks_per_head": [64, 64, 23], "parent_Reader_calls": 151, "candidate_Reader_calls": 151,
    "selected_next_use_Reader_calls": 0, "total_Reader_hard_cap": 302,
    "training_Reader_calls": 0, "native_calls": 0, "solver_calls": 0, "E_reads": 0,
    "V1_label_file_reads": 0, "both_predictions_complete_before_labels": True, "V2_label_file_reads": 1,
    "numeric_brier_gain_strict_numerator": 1, "numeric_brier_gain_strict_denominator": 512,
    "numeric_accuracy_drop_inclusive_numerator": 1, "numeric_accuracy_drop_inclusive_denominator": 50,
    "unit_active_limit_ns": MAX_ACTIVE_NS, "unit_output_limit_bytes": 512 * 1024 * 1024,
    "memory_limit_bytes": 2 * 1024 * 1024 * 1024, "automatic_retries": 0,
    "outer_timeout_seconds": 1300, "outer_tail_max_seconds": 100,
    "outer_logs_and_terminal_costs_separately_observed": True, "outer_log_hard_cap_enforced": False,
    "independent_scientific_selection_only": True, "resume_old_study": False,
    "StudyChain_generation_closure": False, "production_adoption_authority": False,
}


def _members(manifest):
    rows = manifest["files"]
    result = {r["path"]: (r["bytes"], r["sha256"]) for r in rows}
    require(len(result) == len(rows), "unique complete source members")
    return result


def _outer(config, start):
    exit_pin, witness_pin = config["original_exit"], config["original_exit_witness"]
    require(exit_pin["sha256"] == "ca85e3e48f609194707057ec936d8e2b6a6c427a0cf702e37be68b100928e14d"
            and exit_pin["bytes"] == 495
            and witness_pin["sha256"] == "43f68c22da118948ebf69994050e32bd87425ceb3404288a753024c3e1e265e4"
            and witness_pin["bytes"] == 208, "actual completed integration outer originals")
    terminal, witness = decode(pinned(exit_pin, 65536)), decode(pinned(witness_pin, 65536))
    owner = start["runtime_owner"]
    job_root = pathlib.Path(owner["job_directory"])
    require(pathlib.Path(exit_pin["path"]) == job_root / "exit.json"
            and pathlib.Path(witness_pin["path"]) == job_root / "exit.witness.json"
            and terminal["job_id"] == witness["job_id"] == owner["job_id"]
            and terminal["launch_nonce"] == witness["launch_nonce"] == owner["launch_nonce"]
            and witness["exit_sha256"] == exit_pin["sha256"]
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1
            and terminal["exit_code"] == 0 and terminal["output_complete"] is True
            and terminal["output_durable"] is True and terminal["cancelled"] is terminal["timed_out"] is False,
            "old experiment really exited durably; no old runtime authority is reused")
    return {"exit": exit_pin, "witness": witness_pin, "durable_exit_zero": True}


def _cold_outer(config, cold):
    require(config["cold_check_result"]["bytes"] == 4686
            and config["cold_check_result"]["sha256"]
                == "d59171a35d2644cd0f932fe797836cad185dacd0dee8efe55bcabf790bd69e74",
            "exact actually completed V2 cold result")
    expected = {
        "cold_request": ("request.json", 1372, "7f1133018230ec6773ad8082390db914eb5999137871dff9265067774823668e"),
        "cold_exit": ("exit.json", 499, "df130b6af6fef489fdd45e3cb49a1f47fab91100bd4179a9b8464bfa2ddd2924"),
        "cold_exit_witness": ("exit.witness.json", 208, "404e3b07686d33e699f09119ad71031dfe4925522b0545c2ab24a8ce77049d33")}
    job_root = pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac128058-d253-242f9")
    values = {}
    for name, (filename, size, digest) in expected.items():
        require(config[name] == {"path": str(job_root / filename), "bytes": size, "sha256": digest},
                "original cold process material: " + name)
        values[name] = decode(pinned(config[name], 65536))
    request, terminal, witness = (values[name] for name in expected)
    source = pathlib.Path(cold["checker_manifest"]["path"]).parent
    output = pathlib.Path(config["cold_check_result"]["path"]).parent
    require(request["args"] == ["-I", "-B", str(source / "bounded_bvls_cold_check.py"),
                "--checker-manifest", cold["checker_manifest"]["path"],
                "--checker-manifest-sha256", COLD_SOURCE_SHA,
                "--result", config["original_integration_result"]["path"], "--result-sha256", RESULT_SHA,
                "--output", str(output)]
            and request["executable"] == config["python"]["path"]
            and request["job_id"] == terminal["job_id"] == witness["job_id"] == job_root.name
            and request["launch_nonce"] == terminal["launch_nonce"] == witness["launch_nonce"]
            and witness["exit_sha256"] == config["cold_exit"]["sha256"]
            and terminal["exit_code"] == 0 and terminal["output_complete"] is True
            and terminal["output_durable"] is True and terminal["cancelled"] is terminal["timed_out"] is False
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1,
            "actual cold invocation, original checker/input/output and durable terminal agree")
    for name in ("native_originals", "numeric_bounds", "original_read_inventory"):
        pinned(cold[name], 8 * 1048576)


def admit(config_pin, go_pin, source_root):
    config, go = decode(pinned(config_pin, 1048576)), decode(pinned(go_pin, 65536))
    require(config["schema"] == "hepta.learn.moment-v2-validation-inputs.v1"
            and config["method"] == METHOD
            and config["protocol_sha256"] == PROTOCOL and config["scope"] == SCOPE,
            "one independent fixed paired-validation scope")
    require(go["schema"] == "hepta.learn.moment-v2-validation-go.v1"
            and go["status"] == "GO" and go["stage"] == "paired_V2_actual_moment_candidate"
            and go["execution_inputs_sha256"] == config_pin["sha256"]
            and go["source_manifest_sha256"] == config["source_manifest"]["sha256"]
            and go["scope"] == SCOPE and go["method"] == METHOD
            and go["moment_result_sha256"] == config["moment_result"]["sha256"]
            and go["post_result_verification_sha256"] == config["post_result_verification"]["sha256"]
            and go["candidate_sha256"] == config["candidate"]["sha256"]
            and go["profile_sha256"] == config["profile"]["sha256"]
            and go["production_adoption_authority"] is go["StudyChain_generation_closure"] is False,
            "new explicit narrow method/V2 scientific-selection GO")
    result_pin = config["original_integration_result"]
    require(result_pin["sha256"] == RESULT_SHA and result_pin["bytes"] == 11080,
            "exact original real BVLS integration result")
    result = decode(pinned(result_pin, 4 * 1048576))
    old_root = pathlib.Path(result_pin["path"]).parent
    start = decode(pinned(pin(old_root / "INTEGRATION_START.json", 65536), 65536))
    require(start["execution_inputs"] == config["original_execution_inputs"]
            and start["execution_inputs"]["sha256"] == INPUTS_SHA
            and start["execution_go"] == config["original_execution_go"]
            and result["original_start"] == start["original_start"], "same original run input/start/GO")
    old_config = decode(pinned(config["original_execution_inputs"], 1048576))
    old_source = pathlib.Path(old_config["source_root"])
    require(old_config["source_manifest"]["sha256"] == SOURCE_SHA
            and admit_original(config["original_execution_inputs"], config["original_execution_go"],
                               old_source) == old_config, "preserved historical source/input grant")
    source_root = pathlib.Path(source_root)
    require(source_root.is_absolute() and source_root == pathlib.Path(config["source_root"])
            and source_root != old_source, "new complete validation source root")
    old_members = _members(decode(pinned(old_config["source_manifest"], 1048576)))
    current = _members(admit_sources(source_root, config["source_manifest"]))
    require(len(old_members) == 90 and set(current) == set(old_members) | ADDED
            and all(current[name] == value for name, value in old_members.items()),
            "only five added method/V2 sources; all actual original90 unchanged")
    require(all(config[k] == old_config[k] for k in COPIED_FIELDS), "same qualified original A2/assets/runtime")
    retained = decode(pinned(result["candidate_result"], 1048576))
    fitted = retained["actual_fit"]
    require(config["parent"] == fitted["candidate"]["original_parent"]
            and config["profile"] == fitted["profile"]
            and config["parent"]["sha256"] == "fad92aafab7e4726330bec835540e08aafc4b86f1969e6ffcba051243e68c253",
            "unchanged real original source parent and unrenewed profile")
    original_method = decode(pinned(fitted["method"], 1048576))
    profile = checked_profile(config["profile"])
    parent = validate_document(decode(pinned(config["parent"], 65536)), profile)
    candidate = validate_document(decode(pinned(config["candidate"], 65536)), profile)
    require(parent["query_q24"] == candidate["query_q24"] and parent["key_q24"] == candidate["key_q24"]
            and profile["owner_valid_from_unix_ms"] == config["owner_valid_from_ms"] == old_config["owner_valid_from_ms"]
            and profile["owner_expires_unix_ms"] == config["owner_expires_ms"] == old_config["owner_expires_ms"],
            "same actual profile and original unrenewed lease")
    terminal = _outer(config, start)
    cold = decode(pinned(config["cold_check_result"], 8 * 1048576))
    require(cold["schema"] == "hepta.learn.bvls-cold-result.v1"
            and cold["status"] == "ALL_BOUNDED_ORIGINALS_VERIFIED"
            and cold["original_result"] == result_pin and cold["outer_terminal"] == terminal
            and cold["original_source_manifest"] == old_config["source_manifest"]
            and cold["checker_manifest"]["sha256"] == COLD_SOURCE_SHA
            and cold["candidate"]["candidate"] == fitted["candidate"]["candidate"]
            and cold["candidate"]["original_parent"] == config["parent"]
            and cold["new_science_calls"] == {"Reader": 0, "native": 0, "solver": 0, "E_reads": 0}
            and cold["original_results_modified"] is cold["selection_has_run"] is False,
            "successful original independent cold check remains old-candidate evidence only")
    pinned(cold["checker_manifest"], 65536)
    _cold_outer(config, cold)
    moment = admit_moment(config, original_method["inputs"], parent, candidate)
    token(config["study_id"], "new independent experiment name")
    require(config["study_id"] != old_config["study_id"], "separate experiment and cost namespace")
    output, transport = (pathlib.Path(config[name]) for name in ("output_directory", "transport_root"))
    protected = [old_root, old_source, source_root,
                 pathlib.Path(config["curator_result"]["path"]).parent,
                 pathlib.Path(config["a2_source_manifest"]["path"]).parent,
                 pathlib.Path(config["original_execution_inputs"]["path"]).parent,
                 pathlib.Path(config["original_execution_go"]["path"]).parent,
                 pathlib.Path(config_pin["path"]).parent, pathlib.Path(go_pin["path"]).parent,
                 pathlib.Path(config["cold_check_result"]["path"]).parent,
                 pathlib.Path(cold["checker_manifest"]["path"]).parent,
                 pathlib.Path(moment["start"]["diagnostic_result"]["path"]).parent,
                 pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs"),
                 moment["output"], moment["source"], *moment["control_roots"], *moment["protected_roots"],
                 pathlib.Path("/usr"), pathlib.Path("/etc"), pathlib.Path("/proc"),
                 pathlib.Path("/sys"), pathlib.Path("/dev")]
    for side in ("vp.p", "vc.c"):
        for ordinal in range(3):
            operation = f"a2.msr1.v2.s0.{side}.{ordinal:03d}"
            token(config["study_id"] + "." + operation + ".scope", "new A2 scope ID")
            token(config["study_id"] + "." + operation + ".run", "new A2 run ID")
            require(len(str(transport / operation)) <= 72, "original private Unix transport bound")
    require(output.is_absolute() and transport.is_absolute()
            and not output.is_relative_to(transport) and not transport.is_relative_to(output)
            and all(not p.resolve().is_relative_to(q.resolve()) and not q.resolve().is_relative_to(p.resolve())
                    for p in (output, transport) for q in protected),
            "new separate evidence/socket roots outside all original sources, results and data")
    require(not source_root.resolve().is_relative_to(old_root.resolve())
            and not source_root.resolve().is_relative_to(old_source.resolve()), "no original source overwrite")
    qualified_a2(config)
    return config
