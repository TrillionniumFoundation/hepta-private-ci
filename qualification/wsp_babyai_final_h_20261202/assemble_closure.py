"""Assemble a reviewable final closure from exact existing bytes; never unlock or run worlds.

The input binding manifest is private. The generated execution closure remains explicitly false.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time

START = time.monotonic()

def require(value, message):
    if not value:
        raise RuntimeError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def load(path, expected):
    path = Path(path)
    before = path.stat()
    require(not path.is_symlink() and path.is_file() and 0 <= expected["bytes"] <= 134217728,
            "bounded ordinary immutable input")
    require(before.st_size == expected["bytes"], "expected size before input read")
    with path.open("rb") as stream:
        raw = stream.read(expected["bytes"]+1)
    after = path.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "input changed during assembly")
    require(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "exact input pin")
    return raw

def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    require(path.read_bytes() == raw, "assembled file readback")
    return pin(raw)

def save_json(path, obj):
    return save(path, (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())

def native_terminal(status):
    require(status["state"] == "succeeded" and type(status["exit_code"]) is int and status["exit_code"] == 0,
            "original native terminal")
    require(all(status[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed")),
            "durable original terminal")
    require(status["timed_out"] is False and status["cancelled"] is False
            and all(v is False for v in status["log_truncated"].values()), "complete original logs")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True)
    p.add_argument("--bindings-sha256", required=True)
    args = p.parse_args()
    root = Path(args.root).resolve()
    bindings_raw = (root/"CLOSURE_INPUT_BINDINGS.json").read_bytes()
    require(sha(bindings_raw) == args.bindings_sha256, "caller-pinned private binding manifest")
    config = json.loads(bindings_raw)
    require(config["schema"] == "hepta.babyai.final.private_input_bindings.v1"
            and config["execution_authorized"] is False, "review-only closure assembly")
    require(not (root/"FINAL_CLOSURE.json").exists() and not (root/"chunks").exists(),
            "no final execution or prior output prefix before complete closure review")
    files, pins = {}, {}
    for name, item in config["files"].items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts and "\\" not in name,
                "captured artifact name")
        location = item["location"]
        require(not Path(location).is_absolute() and ".." not in Path(location).parts and "\\" not in location,
                "relative final input location")
        raw = load(item["origin"], item)
        destination = root/location
        require(destination.resolve().is_relative_to(root), "final input remains in task root")
        if Path(item["origin"]).resolve() != destination.resolve():
            save(destination, raw)
        else:
            require(destination.read_bytes() == raw, "source input unchanged")
        files[name], pins[name] = raw, {"path": location, **pin(raw)}
    core = importlib.util.module_from_spec(importlib.util.spec_from_loader("final_closure_core", loader=None))
    core.__file__ = str(root/pins["authenticated_records.py"]["path"])
    exec(compile(files["authenticated_records.py"], core.__file__, "exec"), core.__dict__)
    design, endpoints, selection, six = core.fixed_bindings(files["FINAL_DESIGN.json"], files["ENDPOINTS.json"],
        files["SIX_SELECTION_LINEAGE.json"], files["SIX_FAMILY_COMPLETE.json"])
    require(sha(files["rowwise_engine.py"]) == core.ENGINE_SHA256
            and sha(files["exact_statistics.py"]) == core.STATISTICS_SHA256, "unchanged scientific core")
    manifest = json.loads(files["INPUT_MANIFEST.json"])
    require(manifest["files"]["official/weightcode/models/e14_policy.py"]["sha256"] == core.POLICY_SOURCE_SHA256,
            "exact module-order architecture")
    for name, w in endpoints["weights"].items():
        require(pin(files[w["path"]]) == {k:w[k] for k in ("bytes","sha256")}, "six selected exact checkpoint bytes")
    qualification = json.loads(files["QUALIFICATION_RESULT.json"])
    pre = json.loads(files["QUALIFICATION_PRE_MODEL_SEAL.json"])
    qstatus = json.loads(files["QUALIFICATION_NATIVE_STATUS.json"])
    native_terminal(qstatus)
    require(qstatus["job_id"] == "1a235c5356b-50d7-2892"
            and qualification["status"] == "complete" and qualification["all_15_labels_qualified"] is True
            and qualification["training_steps"] == qualification["final_test_worlds"] == 0,
            "original all15 qualification")
    require(pre["runtime_identity_sha256"] == qualification["runtime_identity_sha256"]
            and pre["identity_aliases"] == core.ALIASES, "qualified identity anchors")
    independent = json.loads(files["ALL15_INDEPENDENT_AUDIT.json"])
    require(independent["schema"] == "hepta.babyai.rowwise.independent-artifact-audit.v1"
            and independent["status"] == "ARTIFACT_COHERENCE_PASS", "independent stored-artifact audit")
    required = {"labels":15,"unique_identities":11,"probe_rows_checked":1111,"episode_rows_checked":2816,
                "final_validate_counts_unique_calls":11,"final_validate_episode_existing_record_calls":2816,
                "new_model_forward_calls":0,"new_activation_calculations":0,"new_worlds":0,"new_fit_calls":0}
    require(all(type(independent[k]) is int and independent[k] == v for k,v in required.items()),
            "complete independent original counts and zero new scientific work")
    require(independent["final1024_accessed"] is False and independent["final1024_unlocked"] is False
            and independent["pinned_model_call_order_verified"] is True
            and independent["all_episode_lifecycles_verified"] is True
            and independent["final_counts_bridge"]["sha256"] == sha(files["authenticated_records.py"]),
            "actual final collector bridge audited before final")
    require(independent["source_seal_sha256"] == sha(files["ALL15_INDEPENDENT_SOURCE_SEAL.json"]),
            "independent source seal identity")
    audit_native = json.loads(files["ALL15_INDEPENDENT_NATIVE_CLOSURE.json"])
    native_terminal(audit_native["status"])
    require(audit_native["status"]["job_id"] == audit_native["job_id"]
            and audit_native["source_seal_sha256"] == independent["source_seal_sha256"], "independent native chain")
    for name, count in (("COLLECTOR_FIXTURES_RESULT.json",24),("RESOURCE_FIXTURES_RESULT.json",10)):
        test = json.loads(files[name])
        require(test["status"] == "passed" and test["check_count"] == count
                and test["new_model_forwards"] == test["new_optimizer_steps"] == test["new_worlds"] == 0,
                "fixed zero-model evidence fixtures")
    probe = json.loads(files["KERNEL_PROBE_RESULT.json"])
    require(probe["status"] == "passed" and probe["actual_memory_max_bytes"] == 8589934592
            and probe["actual_CPU_quota"] == {"quota_microseconds":100000,"period_microseconds":100000}
            and probe["new_model_forwards"] == probe["new_optimizer_steps"] == probe["new_worlds"] == 0,
            "actual kernel metadata gate")
    pnative = json.loads(files["PREFLIGHT_NATIVE_CLOSURE.json"])
    require(pnative["status"] == "PREFLIGHT_NATIVE_CHAINS_VERIFIED"
            and pnative["actual_kernel_original_file_info_versions_verified"] is True
            and len(pnative["original_jobs"]) == 3, "original preflight authority and actual file metadata")
    runtime_sha, forward_sha = sha(files["EXPECTED_RUNTIME.json"]), sha(files["forward.py"])
    identities = {}
    for endpoint in endpoints["endpoints"]:
        identity = {"canonical_weights":endpoints["weights"][endpoint["weight"]]["canonical_sha256"],
            "backend":endpoint["backend"],"rule":endpoint.get("rule"),
            "epsilon":1e-5 if endpoint["backend"].startswith("torch") else None,
            "engine_sha256":core.ENGINE_SHA256,"forward_sha256":forward_sha,
            "runtime_contract_sha256":runtime_sha,"batch_size":1}
        identities[endpoint["label"]] = {"identity":identity,"sha256":sha(canonical(identity))}
    for alias, owner in core.ALIASES.items():
        require(identities[alias] == identities[owner], "exact numerical alias")
    profile = {"runtime_contract_sha256":runtime_sha,"engine_sha256":core.ENGINE_SHA256,
        "forward_sha256":forward_sha,"endpoint_declarations_sha256":core.ENDPOINTS_SHA256,
        "endpoint_identities":identities,"qualification_endpoint_identities":pre["endpoint_identities"]}
    protocol = json.loads(files["EXECUTION_PROTOCOL.design.json"])
    final_source = config["source_git"]
    require(final_source["full_readback_verified"] is True, "final source full Git readback")
    env = {"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1",
           "VECLIB_MAXIMUM_THREADS":"1","PYGAME_HIDE_SUPPORT_PROMPT":"1","SDL_VIDEODRIVER":"dummy"}
    native = {"host":"rog","executable":protocol["backend"]["interpreter"],
        "argv_prefix":["-I","-B","-X","pycache_prefix=/dev/null",str(root/pins["final_driver.py"]["path"])],
        "idempotency_keys":protocol["native_evidence"]["request_keys"],"cpu_quota_percent":100,
        "memory_max_bytes":8589934592,"timeout_seconds":600,"env":env,"execution_mode":"operator","platform":"linux",
        "ack_loss_recovery":"original_unknown_plus_kernel_launch_and_durable_terminal_v1"}
    closure = {"schema":"hepta.babyai.final.execution_closure.v1","execution_authorized":False,
        "backend":"H_CPU_FIXED","source_git":final_source,"git_readback_all_sources_equal":True,
        "final_design_sha256":core.DESIGN_SHA256,"authenticated_records_source_sha256":sha(files["authenticated_records.py"]),
        "input_manifest_sha256":sha(files["INPUT_MANIFEST.json"]),"qualification_result_sha256":sha(files["QUALIFICATION_RESULT.json"]),
        "qualification_native_job_id":qstatus["job_id"],"pinned_files":pins,"archived_source_names":sorted(pins),
        "fixed_profile":profile,"native_execution":native,
        "driver_limits":{"whole":560,"setup_science":480,"archive":67108864,"uncompressed":100663296,
                         "rss":8589934592,"file":134217728},
        "artifact_limits":{"archive_bytes":67108864,"uncompressed_bytes":100663296},
        "new_training_steps":0,"no_backend_switch_after_first_world":True,
        "completed_preflight_gate_summary":{"qualification_all15":True,"independent_audit":True,
            "actual_final_record_validator_unique_calls":11,"existing_episode_rows_validated":2816,
            "synthetic_record_fixtures":24,"synthetic_resource_fixtures":10,"actual_kernel_probe":True,
            "original_preflight_native_authorities":3},
        "dispatch_causal_order_contract":{"max_concurrent_tasks":2,"waves":[[i,i+1] for i in range(0,16,2)],
            "rule":"Before starting a new wave, obtain and persist both prior original jobs' official complete durable terminal receipts; persist the next-wave intent with the exact original job IDs/status SHA dependencies. No outcome-driven ordering or replacement.",
            "proof_scope":"Causal observed-terminal barriers enforce max2. The collector wall-clock interval sweep is an additional consistency check that assumes comparable controller and remote clocks; it is not an independent cross-clock hardware proof. No clock offsets are adjusted.",
            "journal_directory":"dispatch","on_failure_or_unrecovered_UNKNOWN":"Stop new dispatch; retain already running originals and complete prefixes. No retries."},
        "preflight_native_closure_sha256":sha(files["PREFLIGHT_NATIVE_CLOSURE.json"]),
        "independent_qualification_audit_sha256":sha(files["ALL15_INDEPENDENT_AUDIT.json"]),
        "private_binding_manifest_sha256":args.bindings_sha256,
        "known_limits":{"original_bridge":"Seven original-rollout equality fields have no second raw copy; fixed source gate plus independent action/operation checks retained.",
            "statistical_population":"Fixed-suite scores deterministic; future-task CP/McNemar interpretation assumes approximately IID pseudorandom seeded tasks.",
            "training_comparison":"Original101 versus explicit-rule families have different information and historical runtime/compute budgets; no matched-information claim.",
            "legacy_native_numeric_fingerprint":"Not authoritative. Full request_digest strings and original request/status nonce determine binding."},
        "new_final_worlds_before_closure_review":0,"root_final_unlock_still_required":True}
    require(sha(files["FINAL_DESIGN.json"]) == closure["final_design_sha256"] and len(pins) >= 53,
            "complete binding family")
    result_pin = save_json(root/"FINAL_CLOSURE.design.json",closure)
    review = {"status":"ALL_PREREQUISITES_ASSEMBLED_FINAL_STILL_LOCKED","closure":result_pin,
        "pinned_files":len(pins),"captured_input_bytes":sum(item["bytes"] for item in pins.values()),
        "new_model_forwards":0,"new_optimizer_steps":0,"new_worlds":0,
        "wall_seconds":time.monotonic()-START,"source_sha256":sha(Path(__file__).read_bytes()),
        "no_permission_or_control_boundaries_changed":True,"source_git":final_source,
        "qualification_archive_pin_retained":{"bytes":27692538,"sha256":"c373f4058662d13d370115cfbfc3b3084edb0110adbeb95ef04418ffa6d38487"}}
    receipt_pin = save_json(root/"CLOSURE_BUILD_RECEIPT.json",review)
    print(json.dumps({"status":review["status"],"closure":result_pin,"receipt":receipt_pin,
                      "pinned_files":len(pins),"new_worlds":0}),flush=True)

if __name__ == "__main__":
    main()
