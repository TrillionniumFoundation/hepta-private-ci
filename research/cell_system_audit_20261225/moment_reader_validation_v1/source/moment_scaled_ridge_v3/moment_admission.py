"""Admission for a new, independently budgeted retained-T1 fit only."""
from fractions import Fraction as F
import pathlib
import time

METHOD = "T1_schur_moment_ridge_v1"
SCOPE = "hepta.learn.T1-schur-moment-ridge.narrow.v1"
DIAGNOSTIC_SOURCE_SHA = "40e0fbe2575449eaacde1b9c450c4de8e0d9817e200fec37b7dc9b5e1591aa8b"
COLD_SHA = "d59171a35d2644cd0f932fe797836cad185dacd0dee8efe55bcabf790bd69e74"
CONTRACT_SHA = "ab574bd19fe9a497800bec5aef4fef2af40208a36ed8fcfbf01217f192b042d2"
INPUTS_SHA = "fa5baafd82c1d9cf763c4d96d85b69d68f373dfc95b72b9108afe75e93c8bcbd"
PARENT_SHA = "fad92aafab7e4726330bec835540e08aafc4b86f1969e6ffcba051243e68c253"
BUDGET = {"wall_seconds": 180, "cpu_seconds": 120, "address_space_bytes": 2 * 1024 ** 3,
          "single_output_bytes": 8 * 1024 ** 2, "artifact_output_limit_bytes": 31 * 1024 ** 2,
          "outer_log_hard_cap_enforced": False, "outer_log_cost_mode": "ACTUAL_TERMINAL_OBSERVATION",
          "max_solver_calls": 1, "max_Reader_calls": 0, "max_hia_f0_calls": 0,
          "max_V1_label_reads": 0, "max_E_reads": 0, "automatic_retries": 0}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def actual_terminal(io, pins, diag):
    require(set(pins) == {"request", "exit", "witness"}, "actual diagnostic outer pins")
    request, terminal, witness = (io.document(pins[k], 65536) for k in ("request", "exit", "witness"))
    root = pathlib.Path(pins["exit"]["path"]).parent
    require(root.parent == pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs")
            and pathlib.Path(pins["request"]["path"]) == root / "request.json"
            and pathlib.Path(pins["witness"]["path"]) == root / "exit.witness.json"
            and request["job_id"] == terminal["job_id"] == witness["job_id"] == root.name
            and request["launch_nonce"] == terminal["launch_nonce"] == witness["launch_nonce"]
            and witness["exit_sha256"] == pins["exit"]["sha256"]
            and terminal["exit_code"] == 0 and terminal["cancelled"] is terminal["timed_out"] is False
            and terminal["output_complete"] is terminal["output_durable"] is True
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1,
            "same actual durable completed diagnostic process")
    require(terminal["log_errors"] == {"stdout": None, "stderr": None}
            and terminal["log_synced"] == {"stdout": True, "stderr": True}
            and terminal["log_truncated"] == {"stdout": False, "stderr": False},
            "complete actual diagnostic logs")
    source = pathlib.Path(diag["source_manifest"]["path"]).parent
    argv = request["args"]
    require(argv[:3] == ["-I", "-B", str(source / "reader_affine_diagnostics.py")]
            and len(argv[3:]) == 10, "actual diagnostic entry and five options")
    pairs = list(zip(argv[3::2], argv[4::2], strict=True))
    require(len({k for k, _ in pairs}) == 5, "unique diagnostic options")
    return request, dict(pairs)


def admit(io, package, config_pin, go_pin, manifest_pin):
    config, go = io.document(config_pin, 65536), io.document(go_pin, 65536)
    require(config["schema"] == "hepta.learn.T1-moment-inputs.v1" and config["scope"] == SCOPE
            and config["method"] == METHOD and config["budget"] == BUDGET
            and config["source_manifest"] == manifest_pin, "independent frozen method configuration")
    require(go["schema"] == "hepta.learn.T1-moment-go.v1"
            and go["status"] == "GO" and go["stage"] == "fit_retained_T1_moment_scaled_ridge_only"
            and go["scope"] == SCOPE and go["method"] == METHOD
            and go["execution_inputs_sha256"] == config_pin["sha256"]
            and go["source_manifest_sha256"] == manifest_pin["sha256"]
            and go["method_contract_sha256"] == CONTRACT_SHA and go["budget"] == BUDGET
            and go["old_formal_study_close_authorized"] is False
            and go["adoption_authority"] is False, "new explicit narrow GO only")
    contract = {"path": str(package / "METHOD_CONTRACT.json"), "bytes": 4077, "sha256": CONTRACT_SHA}
    io.document(contract)
    bindings = io.decode(io.read(package / "SOURCE_BINDINGS.json", 65536))
    require(config["diagnostic_result"] == bindings["diagnostic_result"]
            and config["diagnostic_terminal"] == bindings["diagnostic_terminal"],
            "exact actually observed diagnostic and terminal originals")
    diag = io.document(config["diagnostic_result"])
    require(config["diagnostic_result"]["sha256"] == "d4d854a69dd0f4234116055f8c5a35f4c02b26e8905a22b80b250150d96d1804"
            and config["diagnostic_result"]["bytes"] == 3668894, "actual completed diagnostic result")
    require(diag["schema"] == "hepta.learn.reader-affine-T1-diagnostic.v1"
            and diag["status"] == "ALL_RETAINED_T1_WEIGHT_IDENTITIES_MATCH"
            and diag["source_manifest"]["sha256"] == DIAGNOSTIC_SOURCE_SHA
            and diag["actual_native_rows_checked"] == 256
            and diag["actual_causal_weights_compared"] == 34816
            and diag["new_science_calls"] ==
            {"Reader": 0, "native": 0, "solver": 0, "V1_label_reads": 0, "E_reads": 0}
            and diag["integer_Reader_output_emulated"] is False
            and diag["new_candidate_created"] is False, "actual completed finite T1 arithmetic identity")
    request, options = actual_terminal(io, config["diagnostic_terminal"], diag)
    require(options == {"--cold-result": diag["cold_result"]["path"],
                "--cold-result-sha256": COLD_SHA,
                "--manifest": diag["source_manifest"]["path"],
                "--manifest-sha256": DIAGNOSTIC_SOURCE_SHA,
                "--output": str(pathlib.Path(config["diagnostic_result"]["path"]).parent)},
            "actual diagnostic consumed exactly the declared originals")
    io.pinned(diag["source_manifest"], 65536)
    cold = io.document(diag["cold_result"])
    require(diag["cold_result"]["sha256"] == COLD_SHA
            and cold["status"] == "ALL_BOUNDED_ORIGINALS_VERIFIED"
            and diag["original_integration_result"] == cold["original_result"]
            and diag["original_parent"] == cold["candidate"]["original_parent"]
            and diag["original_parent"]["sha256"] == PARENT_SHA, "same previously authenticated parent")
    original_result = io.document(cold["original_result"])
    start = io.document(cold["original_start"])
    old_config = io.document(start["execution_inputs"])
    require(request["executable"] == old_config["python"]["path"], "diagnostic used original pinned Python")
    retained = io.document(original_result["candidate_result"])
    fit = retained["actual_fit"]
    method = io.document(fit["method"])
    require(method["inputs"] == diag["original_fit_inputs"]
            and method["inputs"]["sha256"] == INPUTS_SHA
            and method["current_head"] == diag["original_parent"], "same T1 fit input and original parent")
    original_inputs = io.document(method["inputs"])
    require(original_inputs["schema"] == "hepta.learn.har.a4-bvls-inputs.v2"
            and original_inputs["generation_parent"] == diag["original_parent"]
            and original_inputs["training_Reader_calls"] == 0
            and len(original_inputs["exact_phi"]) == len(original_inputs["targets"]) == 256,
            "same original T1 population only")
    phi = []
    for row in original_inputs["exact_phi"]:
        require(type(row) is list and len(row) == 25, "retained feature width")
        result = []
        for pair in row:
            require(type(pair) is list and len(pair) == 2
                    and all(type(v) is int for v in pair) and pair[1] > 0,
                    "literal exact feature rational")
            value = F(*pair)
            require([value.numerator, value.denominator] == pair, "canonical original rational")
            result.append(value)
        phi.append(result)
    parent = io.document(diag["original_parent"])
    require(parent["schema"] == "hepta.sequence-reader.head.v1"
            and parent["attention"] == "causal" and parent["modality"] == "multimodal"
            and all(abs(v) == (1 << 23) for v in parent["query_q24"] + parent["key_q24"]),
            "same fixed Reader representation")
    parent_q24 = parent["value_q24"] + parent["local_q24"] + [parent["bias_q24"]]
    profile = io.document(fit["profile"])
    now = time.time_ns() // 1000000
    require(profile["owner_valid_from_unix_ms"] <= now
            and now + BUDGET["wall_seconds"] * 1000 <= profile["owner_expires_unix_ms"],
            "original unchanged profile lease covers the new fixed budget")
    dependency = old_config["baseline_dependencies"]
    require(dependency["sha256"] == "878fb1721785cc0417ccbaac78d70396dcb2e02eca50f933a63b441d1bdda1c7",
            "same actual qualified dependency lock")
    io.pinned(dependency, 65536)
    output = io.checked_path(config["output_directory"])
    protected = [package, pathlib.Path(config_pin["path"]).parent, pathlib.Path(go_pin["path"]).parent,
                 pathlib.Path(config["diagnostic_result"]["path"]).parent,
                 pathlib.Path(diag["source_manifest"]["path"]).parent,
                 pathlib.Path(diag["cold_result"]["path"]).parent,
                 pathlib.Path(cold["checker_manifest"]["path"]).parent,
                 pathlib.Path(cold["original_result"]["path"]).parent,
                 pathlib.Path(old_config["source_root"]),
                 pathlib.Path(start["execution_inputs"]["path"]).parent,
                 pathlib.Path(old_config["curator_result"]["path"]).parent,
                 pathlib.Path(old_config["a2_source_manifest"]["path"]).parent,
                 pathlib.Path(dependency["path"]).parent,
                 pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs"),
                 pathlib.Path("/usr"), pathlib.Path("/etc"), pathlib.Path("/proc"),
                 pathlib.Path("/sys"), pathlib.Path("/dev")]
    require(not output.exists() and output.parent.is_dir()
            and all(not output.is_relative_to(p) and not p.is_relative_to(output) for p in protected),
            "fresh independent output; all old originals protected")
    return {"config": config, "go": go, "output": output, "phi": phi,
            "targets": original_inputs["targets"], "parent": parent, "parent_q24": parent_q24,
            "parent_pin": diag["original_parent"], "profile_pin": fit["profile"],
            "profile": profile, "input_pin": method["inputs"], "dependency": dependency,
            "diagnostic": diag, "method_contract": contract}

