"""Bind the sole cumulative-eight endpoint to its actual reproduction.

Only bounded original bytes and saved metadata are read. No numeric model,
native codec, matrix compiler, optimizer or posterior evaluator is imported.
The historical completed execution and the separately authorized reproduction
remain distinct. Their costs are retained; neither is relabelled as recovery.
"""
import hashlib
import json
import struct
import zipfile
from io import BytesIO
from pathlib import PurePosixPath

NATIVE_KEY = "wsp601614-q147-native-cumulative8-continuation-20261220-v1"
EXECUTION_KEY = "wsp601614-q147-native-cumulative8-recovery-reproduction-20261220-v1"
SEED_KEY = "wsp601614-q147-native-fixed-sweep-20261220-v1"
ENDPOINT_NAME = "native_outputs/215.bin"
ENDPOINT_BYTES = 129224
D, M, CALLS = 147, 13459, 189
CORE_MEMBERS = {
    "FINAL_NATIVE_OUTPUT.bin", "FINAL_X147.f64le", "NATIVE_RESULT.json",
    "NATIVE_POSTCHECK.json", "NATIVE_CALL_RESULTS.json", "NATIVE_PACK_MANIFEST.json",
    "NATIVE_DATA_BINDING.json", "NATIVE_PROTOCOL.json", "NATIVE_SOURCE_MANIFEST.json",
    "SHARED_NATIVE_ADMISSION.json", "SEED_FIRST_ROUND_26.bin",
    "CONTINUATION_PREDECESSOR.json", "REPRODUCTION_BYTE_COMPARISON.json",
    "NATIVE_RECOVERY_ENVELOPE.json", "ORIGINAL_CUMULATIVE8_RESULT.json",
    "ORIGINAL_CUMULATIVE8_PROCESS_RECEIPT.json", "ORIGINAL_CUMULATIVE8_EXEC_TOOL_OBSERVATION.json",
    "PRIOR_ZERO_CHILD_PROCESS_RECEIPT.json", "PRIOR_ZERO_CHILD_EXEC_TOOL_OBSERVATION.json",
}
TERMINAL_MEMBERS = {
    "NATIVE_PROCESS_RECEIPT.json", "NATIVE_EXEC_TOOL_OBSERVATION.json",
    "NATIVE_LOCAL_ARTIFACT_MANIFEST.json", "NATIVE_SAVED_BYTES_READBACK.json",
    "NATIVE_LIBRARY_RETENTION.json",
}
BINDING_ROLES = (
    "exact_problem_sha256", "run_contract_sha256", "projected_ordered_rows_sha256",
    "objective_v_sha256", "initial_state_sha256", "preceding_output_sha256",
    "current_block_rows_sha256", "owner_generation_profile_sha256",
)

def need(ok, message):
    if not ok:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def parse(raw):
    def unique(items):
        out = {}
        for key, value in items:
            need(key not in out, "duplicate upstream JSON key")
            out[key] = value
        return out
    def bad(_):
        raise ValueError("nonfinite upstream JSON token")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()

def same_pin(raw, item):
    return pin(raw) == {key: item[key] for key in ("bytes", "sha256")}

def get_path(value, path):
    need(isinstance(path, list) and 1 <= len(path) <= 12, "finite original JSON field path")
    for step in path:
        if type(step) is str:
            need(type(value) is dict and step in value, "original object field exists")
        else:
            need(type(step) is int and type(value) is list and 0 <= step < len(value),
                 "original list index exists")
        value = value[step]
    return value

def process_completed(value, key):
    need(value["scientific_key"] == key
         and type(value["child_exit_code"]) is int and value["child_exit_code"] == 0
         and type(value["parent_exit_code"]) is int and value["parent_exit_code"] == 0
         and value["child_terminal_confirmed"] is True and value["child_timed_out"] is False
         and value["scientific_child_launches"] == 1
         and value["subprocess_launch_attempts"] == 1 and value["Popen_returned"] is True
         and value["automatic_retry"] is False, "one actual completed native child")

def external_terminal(value, key, process_raw):
    terminal = value["terminal"]
    need(type(terminal["exit_code"]) is int and terminal["exit_code"] == 0,
         "actual outer original tool terminal")
    output = parse(terminal["output"])
    need(output["key"] == key and output["exit_code"] == output["child_exit_code"] == 0
         and output["child_terminal_confirmed"] is True
         and same_pin(process_raw, output["receipt"]), "outer terminal binds the same process bytes")

def bind_reproduction(raw, docs, contract):
    proc = docs["NATIVE_PROCESS_RECEIPT.json"]
    process_completed(proc, EXECUTION_KEY)
    need(proc["historical_numerical_template_key"] == NATIVE_KEY
         and proc["attempt_number"] == 2 and proc["new_execution_is_reproduction"] is True
         and proc["old_raw_artifact_recovery_claimed"] is False
         and proc["official_cloud_attestation_claimed"] is False
         and proc["input_and_source_bytes_unchanged_after"] is True
         and proc["worker_execution_completed"] is True and proc["worker_evidence_complete"] is True
         and proc["worker_resource_gate_passed"] is True and proc["parent_final_resource_gate_passed"] is True
         and same_pin(raw["NATIVE_RESULT.json"], proc["original_worker_result"]),
         "actual reproduction identity and original child result")
    env = docs["NATIVE_RECOVERY_ENVELOPE.json"]
    need(proc["envelope_sha256"] == pin(raw["NATIVE_RECOVERY_ENVELOPE.json"])["sha256"]
         and env["scientific_key"] == EXECUTION_KEY and env["payload_scientific_key"] == NATIVE_KEY
         and env["attempt_number"] == 2 and env["reproduction_of_completed_run"] is True
         and env["original_artifact_recovery_claimed"] is False
         and env["historical_native_calls_already_completed"] == 216
         and env["additional_duplicate_native_calls"] == 189
         and same_pin(raw["NATIVE_PROTOCOL.json"], env["protocol"]), "two-layer identity")
    tool = docs["NATIVE_EXEC_TOOL_OBSERVATION.json"]
    external_terminal(tool, EXECUTION_KEY, raw["NATIVE_PROCESS_RECEIPT.json"])
    request = parse(tool["request_read"]["output"])
    need(request["scientific_key"] == EXECUTION_KEY and request["payload_scientific_key"] == NATIVE_KEY
         and request["attempt_number"] == 2
         and same_pin(raw["NATIVE_RECOVERY_ENVELOPE.json"], request["envelope"])
         and request["additional_duplicate_native_calls"] == 189
         and tool["new_separately_authorized_duplicate_calls"] == 189
         and tool["original_189_numerical_calls_repeated_under_new_identity"] is True
         and tool["old_execution_identity_reused"] is False
         and tool["old_raw_artifact_recovery_claimed"] is False,
         "original external request and terminal, without concealing repeated work")
    old_proc = docs["ORIGINAL_CUMULATIVE8_PROCESS_RECEIPT.json"]
    old_result = docs["ORIGINAL_CUMULATIVE8_RESULT.json"]
    process_completed(old_proc, NATIVE_KEY)
    external_terminal(docs["ORIGINAL_CUMULATIVE8_EXEC_TOOL_OBSERVATION.json"],
                      NATIVE_KEY, raw["ORIGINAL_CUMULATIVE8_PROCESS_RECEIPT.json"])
    need(old_result["scientific_key"] == NATIVE_KEY and old_result["execution_completed"] is True
         and old_result["scientific_steps_completed"] is True and old_result["evidence_complete"] is True
         and old_result["resource_gate_passed"] is True and old_result["exit_code"] == 0
         and old_result["native_counts"]["target_calls_returned"] == 189
         and same_pin(raw["ORIGINAL_CUMULATIVE8_RESULT.json"], old_proc["original_worker_result"]),
         "historical 189 calls already completed")
    for role, name in (("result", "ORIGINAL_CUMULATIVE8_RESULT.json"),
                       ("process", "ORIGINAL_CUMULATIVE8_PROCESS_RECEIPT.json"),
                       ("external_tool", "ORIGINAL_CUMULATIVE8_EXEC_TOOL_OBSERVATION.json"),
                       ("postcheck", "NATIVE_POSTCHECK.json")):
        need(same_pin(raw[name], env["original_observations"][role]),
             "historical observation remains byte-bound: " + role)
    failed = docs["PRIOR_ZERO_CHILD_PROCESS_RECEIPT.json"]
    failed_tool = docs["PRIOR_ZERO_CHILD_EXEC_TOOL_OBSERVATION.json"]
    need(failed["scientific_key"] == EXECUTION_KEY and failed["parent_exit_code"] == 2
         and failed["scientific_child_launches"] == failed["subprocess_launch_attempts"] == 0
         and failed["Popen_returned"] is False and failed["child_exit_code"] is None
         and failed_tool["dispatch"]["exit_code"] == 2, "prior real zero-child failure is retained")
    failed_output = parse(failed_tool["dispatch"]["output"])
    need(failed_output["key"] == EXECUTION_KEY and failed_output["exit_code"] == 2
         and failed_output["child_exit_code"] is None
         and failed_output["child_terminal_confirmed"] is False
         and same_pin(raw["PRIOR_ZERO_CHILD_PROCESS_RECEIPT.json"], failed_output["receipt"]),
         "original pre-child failure tool response binds exact receipt")
    for prefix in (proc["prior_zero_child_failure"], env["prior_failed_attempt"]):
        need(same_pin(raw["PRIOR_ZERO_CHILD_PROCESS_RECEIPT.json"], prefix["process"])
             and same_pin(raw["PRIOR_ZERO_CHILD_EXEC_TOOL_OBSERVATION.json"], prefix["external_tool"])
             and prefix["scientific_child_launches"] == prefix["native_calls"] == 0
             and prefix["parent_CPU_seconds"] == failed["parent_CPU_seconds"]
             and prefix["whole_wrapper_wall_seconds"] == failed["whole_wrapper_wall_seconds"]
             and prefix["old_claim_and_failure_preserved"] is True,
             "original failed-attempt bytes and costs are not reset")
    history = proc["completed_historical_run_and_duplicate_cost"]
    need(history["old_execution_completed"] is True
         and history["old_template_key"] == NATIVE_KEY and history["new_execution_key"] == EXECUTION_KEY
         and history["new_duplicate_native_calls_if_complete"] == 189
         and history["cumulative_native_calls_if_complete_including_original27"] == 405
         and history["old_raw_artifact_recovery_claimed"] is False
         and history["old_child_wait4_resources"] == old_proc["child_wait4_resources"]
         and history["old_child_wall_seconds"] == old_proc["child_wall_seconds"]
         and history["old_whole_wrapper_wall_seconds"] == old_proc["whole_wrapper_wall_seconds"],
         "complete historical and duplicate cost relationship")
    comparison = docs["REPRODUCTION_BYTE_COMPARISON.json"]
    need(comparison["new_execution_key"] == EXECUTION_KEY
         and comparison["historical_template_key"] == NATIVE_KEY
         and comparison["new_execution_is_duplicate_work"] is True
         and comparison["old_raw_artifact_recovery_claimed"] is False
         and comparison["all189_full_output_SHA_verified"] is True
         and comparison["all379_retained_logical_record_SHA_verified"] is True
         and comparison["all_required_original_observed_byte_identities_match"] is True
         and comparison["output_byte_reconstructions"] == 189
         and comparison["shared_decoder_posterior_native_model_calls_in_this_comparator"] == 0
         and same_pin(raw["FINAL_NATIVE_OUTPUT.bin"], comparison["retained_final_output"])
         and same_pin(raw["FINAL_X147.f64le"], comparison["retained_final_x"])
         and comparison["new_postcheck_sha256"] == pin(raw["NATIVE_POSTCHECK.json"])["sha256"]
         and same_pin(raw["REPRODUCTION_BYTE_COMPARISON.json"],
                      proc["reproduction_byte_comparison"]["comparison"]),
         "saved byte-comparison result; no new 189-object reconstruction here")
    for key in ("last_actual_output_sha256", "point_x_sha256", "lambda_sha256"):
        need(old_result["proposal"][key] == docs["NATIVE_RESULT.json"]["proposal"][key],
             "old observed and newly reproduced endpoint identities")
    retention = docs["NATIVE_LIBRARY_RETENTION.json"]
    expected = contract["upstream_full_actual_archive"]
    need(retention["status"] == "succeeded" and retention["current_version_number"] == 0
         and retention["library_file_id"] == expected["library_file_id"]
         and retention["file_id"] == expected["file_id"]
         and retention["file_size_bytes"] == expected["bytes"]
         and retention["actual_archive_sha256"] == expected["sha256"]
         and retention["all81_members_full_SHA_verified"] is True,
         "normal full-archive retention observation, not a provider attestation")
    return {
        "original_seed27": None,
        "historical_completed189": {"native_calls": 189,
            "process": pin(raw["ORIGINAL_CUMULATIVE8_PROCESS_RECEIPT.json"]),
            "child_wait4_resources": old_proc["child_wait4_resources"],
            "child_wall_seconds": old_proc["child_wall_seconds"],
            "parent_CPU_seconds": old_proc["parent_CPU_seconds"],
            "whole_wrapper_wall_seconds": old_proc["whole_wrapper_wall_seconds"]},
        "prior_failed_zero_child_attempt": {"native_calls": 0,
            "process": pin(raw["PRIOR_ZERO_CHILD_PROCESS_RECEIPT.json"]),
            "parent_CPU_seconds": failed["parent_CPU_seconds"],
            "whole_wrapper_wall_seconds": failed["whole_wrapper_wall_seconds"]},
        "new_reproduction189": {"native_calls": 189,
            "process": pin(raw["NATIVE_PROCESS_RECEIPT.json"]),
            "child_wait4_resources": proc["child_wait4_resources"],
            "child_wall_seconds": proc["child_wall_seconds"],
            "parent_CPU_seconds": proc["parent_CPU_seconds"],
            "whole_wrapper_wall_seconds": proc["whole_wrapper_wall_seconds"]},
        "physical_native_calls_including_seed": 405,
        "new_consumer_native_calls": 0,
        "raw_provenance": "new authorized reproduction, not recovered original run bytes",
        "old_loss_not_removed_by_same_SHA": True,
    }

def bind_seed(raw, docs, native_protocol, admission, bindings, costs):
    predecessor = docs["CONTINUATION_PREDECESSOR.json"]
    need(predecessor["schema"] == "hepta.q147.cumulative8.predecessor.v1"
         and predecessor["old_scientific_key"] == SEED_KEY
         and predecessor["new_scientific_key"] == NATIVE_KEY
         and predecessor["inherited_completed_sweeps"] == 1
         and predecessor["new_fixed_sweeps"] == 7 and predecessor["cumulative_sweeps"] == 8
         and predecessor["new_target_calls"] == 189
         and predecessor["old_F32_original46686_gate_is_separate"] is True
         and predecessor["no_intermediate_candidate_selection"] is True
         and same_pin(raw["CONTINUATION_PREDECESSOR.json"], native_protocol["private_inputs"]["predecessor"]),
         "same prior complete state under an explicit new contract")
    members = predecessor["members"]
    pins = native_protocol["predecessor_members"]
    need(len(members) == 10 and set(members) == set(pins), "all ten original predecessor roles")
    old = {}
    old_raw = {}
    for role, item in members.items():
        value = item["utf8"].encode()
        need(same_pin(value, item) and same_pin(value, pins[role]),
             "whole original predecessor bytes: " + role)
        old_raw[role], old[role] = value, parse(value)
    seed = raw["SEED_FIRST_ROUND_26.bin"]
    need(len(seed) == ENDPOINT_BYTES
         and same_pin(seed, native_protocol["private_inputs"]["seed_output"]),
         "complete inherited first-round wire")
    need(list(struct.unpack_from("<16Q", seed)) ==
         [int.from_bytes(b"HDCOUT01","little"),1,0,0,D,M,147,13312,0,1,13312,147,147,0,1,(1<<64)-1],
         "old seed cursor and complete output metadata")
    old_result, old_proc = old["old_result"], old["old_process"]
    process_completed(old_proc, SEED_KEY)
    external_terminal(old["external_tool_observation"], SEED_KEY, old_raw["old_process"])
    need(old_result["scientific_key"] == SEED_KEY and old_result["execution_completed"] is True
         and old_result["scientific_steps_completed"] is True and old_result["evidence_complete"] is True
         and old_result["exit_code"] == 0 and old_result["native_counts"]["target_calls_returned"] == 27
         and same_pin(old_raw["old_result"], old_proc["original_worker_result"])
         and old["root_byte_review"]["all17_actual_artifact_full_SHA_verified"] is True
         and old["root_byte_review"]["all55_original_logical_objects_full_SHA_verified"] is True
         and old["old_calls"]["complete_sweep"] is True
         and len(old["old_calls"]["calls"]) == 27
         and same_pin(seed, old["old_calls"]["calls"][-1]["output"])
         and same_pin(seed, old["old_pack"]["objects"][53]), "completed first sweep")
    seed_x = seed[384:384 + D*8]
    seed_lambda = seed[384 + D*8:384 + (D+M)*8]
    need(old_result["proposal"]["last_actual_output_sha256"] == pin(seed)["sha256"]
         and old_result["proposal"]["point_x_sha256"] == pin(seed_x)["sha256"]
         and old_result["proposal"]["lambda_sha256"] == pin(seed_lambda)["sha256"]
         and old["old_postcheck"]["projection"]["point_x_sha256"] == pin(seed_x)["sha256"]
         and old["old_postcheck"]["projection"]["nonnegative_lambda_sha256"] == pin(seed_lambda)["sha256"],
         "the actual old primal and full lambda, never an RN32 replacement")
    old_bindings = {role:seed[128+32*i:160+32*i].hex() for i,role in enumerate(BINDING_ROLES)}
    for role in ("exact_problem_sha256", "projected_ordered_rows_sha256", "objective_v_sha256"):
        need(old_bindings[role] == bindings[role], "same common problem and objective: " + role)
    owner = native_protocol["research_owner_generation_profile"]
    need(old_bindings["run_contract_sha256"] == pin(old_raw["old_protocol"])["sha256"]
         and owner["inherited_parent_protocol_sha256"] == old_bindings["run_contract_sha256"]
         and owner["inherited_seed_output_sha256"] == pin(seed)["sha256"]
         and owner["research_namespace"] == NATIVE_KEY and owner["generation"] == 0
         and owner["production_owner_or_pointer_mutation"] is False
         and old["old_data_binding"]["native_adapter"] == admission["native_metadata"],
         "new namespace does not reset the inherited numerical state")
    handoff = docs["NATIVE_DATA_BINDING.json"]["predecessor_handoff"]
    need(handoff["seed_output_sha256"] == pin(seed)["sha256"]
         and handoff["seed_x_sha256"] == pin(seed_x)["sha256"]
         and handoff["seed_lambda_sha256"] == pin(seed_lambda)["sha256"]
         and handoff["old_target_calls_repeated"] == 0
         and handoff["intermediate_candidate_selection"] is False,
         "original caller's complete handoff agrees with retained seed")
    costs["original_seed27"] = {
        "native_calls":27,"process":pin(old_raw["old_process"]),
        "child_wait4_resources":old_proc["child_wait4_resources"],
        "child_wall_seconds":old_proc["child_wall_seconds"],
        "parent_CPU_seconds":old_proc["parent_CPU_seconds"],
        "whole_wrapper_wall_seconds":old_proc["whole_wrapper_wall_seconds"]}
    return seed_x + seed_lambda

def bind(raw_zip, protocol, count, budget):
    budget("before_native_endpoint_binding", 0)
    need(count.get("native_endpoint_bindings_started", 0) == 0, "one final endpoint binding")
    count["native_endpoint_bindings_started"] = 1
    contract = protocol["native_endpoint_binding"]
    need(type(contract) is dict and contract["native_scientific_key"] == NATIVE_KEY
         and contract["actual_reproduction_execution_key"] == EXECUTION_KEY
         and contract["selected_object"] == ENDPOINT_NAME
         and contract["selected_call_ordinal"] == 215
         and contract["endpoint_is_absolute_Q147"] is True
         and contract["earlier_iterate_selection_allowed"] is False,
         "only the unique cumulative-eight absolute point")
    member_pins = contract["member_pins"]
    need(set(member_pins) == CORE_MEMBERS | TERMINAL_MEMBERS
         and set(contract["terminal_original_members"]) == TERMINAL_MEMBERS,
         "exact 24 provenance roles")
    with zipfile.ZipFile(BytesIO(raw_zip)) as archive:
        infos = archive.infolist()
        need(len(infos) == 24 and set(archive.namelist()) == set(member_pins)
             and all(not info.is_dir() and info.file_size <= 1 << 20
                     and PurePosixPath(info.filename).name == info.filename
                     and info.filename not in (".", "..") for info in infos)
             and sum(info.file_size for info in infos) <= 2 << 20,
             "bounded complete flat endpoint evidence")
        raw = {info.filename: archive.read(info.filename) for info in infos}
    for name, item in member_pins.items():
        need(same_pin(raw[name], item), "whole evidence SHA: " + name)
    docs = {name:parse(value) for name,value in raw.items() if name.endswith(".json")}
    required = {"actual_child_exit_zero":0,"actual_parent_exit_zero":0,
                "actual_timeout_false":False,"actual_collection_complete":True}
    checks = contract["terminal_checks"]
    need(type(checks) is list and len(checks) == 4
         and {item["role"] for item in checks} == set(required), "all actual terminal roles")
    for item in checks:
        expected = required[item["role"]]
        need(item["member"] in TERMINAL_MEMBERS
             and type(item["expected"]) is type(expected) and item["expected"] == expected,
             "real terminal observation role")
        observed = get_path(docs[item["member"]], item["path"])
        need(type(observed) is type(expected) and observed == expected,
             "completed carrier observation: " + item["role"])
    result, post = docs["NATIVE_RESULT.json"], docs["NATIVE_POSTCHECK.json"]
    calls, pack = docs["NATIVE_CALL_RESULTS.json"], docs["NATIVE_PACK_MANIFEST.json"]
    native_protocol = docs["NATIVE_PROTOCOL.json"]
    admission, data_binding = docs["SHARED_NATIVE_ADMISSION.json"], docs["NATIVE_DATA_BINDING.json"]
    sources = docs["NATIVE_SOURCE_MANIFEST.json"]
    native_protocol_sha = pin(raw["NATIVE_PROTOCOL.json"])["sha256"]
    need(result["schema"] == "hepta.q147-native-continuation.result.v1"
         and result["scientific_key"] == NATIVE_KEY
         and all(result[k] is True for k in ("execution_completed","scientific_steps_completed",
             "evidence_complete","resource_gate_passed","input_and_source_bytes_preserved","host_profile_preserved"))
         and type(result["exit_code"]) is int and result["exit_code"] == 0
         and result["protocol_sha256"] == native_protocol_sha
         and result["model_checkpoints_created"] == 0
         and result["quality_or_production_admission"] is False
         and result["forbidden_action_attempts"] == [], "original completed numerical payload")
    need(native_protocol["schema"] == "hepta.q147-native-continuation.protocol.v1"
         and native_protocol["scientific_key"] == NATIVE_KEY
         and native_protocol["target_calls"] == CALLS
         and native_protocol["sweeps"] == 8 and native_protocol["inherited_sweeps"] == 1
         and native_protocol["new_sweeps"] == 7
         and native_protocol["dimension"] == D and native_protocol["rows"] == M,
         "fixed original seven-new-sweep schedule")
    required_counts = {"native_proposer_sweeps_started":7,"native_proposer_sweeps_completed":7,
        "target_call_intents":189,"target_calls_returned":189,
        "verified_row_attempts":94213,"verified_row_commits":94213,
        "continuous_parameter_proposals_returned":1,"whole_model_candidates_created":0,
        "cumulative_sweeps_before":1,"cumulative_sweeps_after":8,"old_target_calls_repeated":0}
    need(all(result["native_counts"].get(k) == v for k,v in required_counts.items())
         and calls["counts"] == result["native_counts"]
         and calls["complete_continuation"] is True and calls["intermediate_candidate_selection"] is False
         and result["counts"]["exact_postcheck_intents"] == result["counts"]["exact_postchecks_returned"] == 1
         and result["counts"]["model_checkpoints_created"] == 0,
         "fixed 189-call payload and sole continuous posterior")
    costs = bind_reproduction(raw, docs, contract)
    manifest = docs["NATIVE_LOCAL_ARTIFACT_MANIFEST.json"]
    readback = docs["NATIVE_SAVED_BYTES_READBACK.json"]
    need(same_pin(raw["NATIVE_LOCAL_ARTIFACT_MANIFEST.json"],
                  docs["NATIVE_PROCESS_RECEIPT.json"]["local_artifact_manifest"])
         and manifest["official_provider_manifest"] is False
         and len(manifest["files"]) == 17 and all(item["present"] is True for item in manifest["files"])
         and manifest["total_bytes"] == sum(item["bytes"] for item in manifest["files"]) == 21087539
         and readback["all17_full_SHA_verified"] is True
         and readback["source_local_artifact_manifest"] == pin(raw["NATIVE_LOCAL_ARTIFACT_MANIFEST.json"])
         and readback["files"] == [{k:item[k] for k in ("path","bytes","sha256")} for item in manifest["files"]]
         and readback["total_bytes"] == manifest["total_bytes"]
         and readback["numeric_or_native_calls"] == 0
         and readback["logical379_or_output189_decodes_repeated"] is False
         and readback["endpoint_reconstruction_performed_by_this_preparation"] is False
         and readback["old_raw_artifact_recovery_claimed"] is False,
         "complete retained reproduction-byte check, not sparse size or a new decoder")
    artifact_map = {item["path"]:item for item in manifest["files"]}
    for member, path in (("NATIVE_RESULT.json","RESULT.json"),("NATIVE_POSTCHECK.json","POSTCHECK.json"),
            ("NATIVE_CALL_RESULTS.json","CALL_RESULTS.json"),("NATIVE_PACK_MANIFEST.json","PACK_MANIFEST.json"),
            ("NATIVE_DATA_BINDING.json","DATA_BINDING.json"),("NATIVE_SOURCE_MANIFEST.json","SOURCE_MANIFEST.json")):
        need(same_pin(raw[member], artifact_map["scientific/"+path]), "original collected metadata: " + path)
    need(same_pin(raw["NATIVE_PACK_MANIFEST.json"], result["pack_manifest"])
         and pack["schema"] == "hepta.q147-native-continuation.lossless-evidence.v1"
         and pack["all_objects_complete"] is True
         and pack["completed_objects"] == pack["completed_normal_objects"] == pack["expected_objects"] == 379
         and pack["actual_raw_bytes"] == 18810440
         and pack["compression"] == "structural byte records; no entropy compression"
         and pack["first_global_ordinal"] == 27 and pack["last_global_ordinal"] == 215
         and pack["metadata_failures"] == {}, "complete original compact-evidence commitment")
    for part in pack["parts"]:
        item = artifact_map["scientific/"+part["path"]]
        need({k:item[k] for k in ("bytes","sha256")} == {k:part[k] for k in ("bytes","sha256")},
             "whole saved part covered by preparation readback")
    objects = pack["objects"]
    expected = [name for i in range(27,216)
                for name in ("compact/native_inputs/%03d.wire.rec"%i,
                             "compact/native_outputs/%03d.bin.rec"%i)]
    expected.append("exact/all_slacks.signed3200le")
    need([item["path"] for item in objects] == expected, "all original logical records in order")
    ordered_calls = calls["calls"]
    need(len(ordered_calls) == CALLS, "all 189 original call records")
    previous = pin(raw["SEED_FIRST_ROUND_26.bin"])["sha256"]
    for k,call in enumerate(ordered_calls):
        budget("saved_call_chain_metadata",k)
        ordinal,block,sweep = 27+k,k%27,1+k//27
        first,n = block*512,min(512,M-block*512)
        need(call["ordinal"] == ordinal and call["new_call_ordinal"] == k
             and call["global_first_row"] == first and call["block_rows"] == n
             and call["attempted_rows"] == call["committed_rows"] == n
             and call["cumulative_sweep"] == sweep+1
             and call["next_first_row"] == (0 if block==26 else first+n)
             and call["next_sweep"] == (sweep+1 if block==26 else sweep)
             and call["full_u64_return"] == call["ABI_status_high32"] == call["Core_status_low32"] == 0
             and call["actual_state_and_complete_lambda_admitted"] is True
             and call["all_canaries_unchanged"] is True and call["readonly_inputs_unchanged"] is True
             and call["previous_actual_output_sha256"] == previous,
             "full-u64 success and original predecessor/cursor chain")
        for offset,role,path in ((0,"input","native_inputs/%03d.wire"%ordinal),
                                 (1,"output","native_outputs/%03d.bin"%ordinal)):
            item = call[role]
            need(item["path"] == path and item["encoding"] == "HQ147C01-explicit-scratch-v1"
                 and item["whole_byte_roundtrip_passed"] is True and item["storage"] == objects[2*k+offset],
                 "actual full-object identity and lossless stored record")
        previous = call["output"]["sha256"]
    endpoint = raw["FINAL_NATIVE_OUTPUT.bin"]
    final_call, final_pin = ordered_calls[-1], ordered_calls[-1]["output"]
    need(final_pin["path"] == ENDPOINT_NAME and len(endpoint) == ENDPOINT_BYTES
         and same_pin(endpoint, final_pin)
         and readback["final_output"] == pin(endpoint)
         and same_pin(endpoint, contract["expected_final_output"]), "the sole actual ordinal215 bytes")
    need(list(struct.unpack_from("<16Q",endpoint)) ==
         [int.from_bytes(b"HDCOUT01","little"),1,0,0,D,M,147,13312,7,8,107525,147,147,0,8,(1<<64)-1],
         "exact final cursor, cumulative committed count and sentinel")
    original_input_header = bytes.fromhex(final_call["expected_header_hex"])
    need(len(original_input_header) == 384 and endpoint[128:384] == original_input_header[128:384],
         "all eight final bindings unchanged")
    bindings = {role:endpoint[128+32*i:160+32*i].hex() for i,role in enumerate(BINDING_ROLES)}
    x = endpoint[384:384+D*8]
    lambdas = endpoint[384+D*8:384+(D+M)*8]
    need(raw["FINAL_X147.f64le"] == x and readback["final_x"] == pin(x)
         and same_pin(x,contract["expected_final_x"])
         and same_pin(lambdas,contract["expected_final_lambda"]), "full point and complete lambda identity")
    proposal = result["proposal"]
    need(proposal["complete_native_continuation"] is True and proposal["complete_exact_posterior_check"] is True
         and proposal["cumulative_sweeps"] == 8 and proposal["inherited_sweeps"] == 1
         and proposal["new_sweeps"] == 7 and proposal["old_sweep_repeated"] is False
         and proposal["last_actual_output_sha256"] == pin(endpoint)["sha256"]
         and proposal["point_x_sha256"] == pin(x)["sha256"]
         and proposal["lambda_sha256"] == pin(lambdas)["sha256"], "same sole final continuous proposal")
    need(bindings["run_contract_sha256"] == native_protocol_sha
         and bindings["exact_problem_sha256"] == native_protocol["exact_problem_sha256"]
         and bindings["projected_ordered_rows_sha256"] == native_protocol["native_matrix_sha256"]
         and bindings["preceding_output_sha256"] == final_call["previous_actual_output_sha256"]
         and bindings["current_block_rows_sha256"] == final_call["current_block_rows_sha256"]
         and bindings["owner_generation_profile_sha256"] ==
             pin(canonical(native_protocol["research_owner_generation_profile"]))["sha256"],
         "same source problem, ordered rows, predecessor and declared research owner generation")
    need(admission["schema"] == "hepta.q147.common-rows.native-consumption-admission.v1"
         and admission["complete_shared_compilation_succeeded"] is True
         and admission["lossless_native_row_metadata_admission_passed"] is True
         and admission["decode_expectations"] == protocol["shared_decoder_expected"]
         and admission["native_metadata"]["native_matrix_sha256"] == bindings["projected_ordered_rows_sha256"]
         and admission["exact_problem_sha256"] == bindings["exact_problem_sha256"]
         and data_binding["shared_admission_sha256"] == pin(raw["SHARED_NATIVE_ADMISSION.json"])["sha256"]
         and data_binding["native_adapter"] == admission["native_metadata"]
         and sources["protocol_sha256"] == native_protocol_sha
         and sources["private_inputs"] == native_protocol["private_inputs"]
         and sources["source_files"] == [native_protocol["source_files"][name] for name in sorted(native_protocol["source_files"])]
         and same_pin(raw["SHARED_NATIVE_ADMISSION.json"],native_protocol["private_inputs"]["shared_admission"]),
         "same complete original shared-data admission and source commitments")
    seed_state = bind_seed(raw,docs,native_protocol,admission,bindings,costs)
    endpoints = calls["round_endpoints"]
    need(len(endpoints) == 8 and endpoints[0]["inherited"] is True
         and endpoints[0]["output_sha256"] == pin(raw["SEED_FIRST_ROUND_26.bin"])["sha256"],
         "the original inherited endpoint is retained, not selected")
    for i,item in enumerate(endpoints[1:],2):
        ordinal = 27*i-1
        need(item["cumulative_sweep"] == i and item["global_last_ordinal"] == ordinal
             and item["inherited"] is False
             and item["intermediate_candidate_selection_or_postcheck"] is False
             and item["output"] == ordered_calls[ordinal-27]["output"],
             "each saved round endpoint has no intermediate candidate selection")
    exact = post["projection"]
    need(exact["point_x_sha256"] == pin(x)["sha256"]
         and exact["nonnegative_lambda_sha256"] == pin(lambdas)["sha256"]
         and exact["matrix_sha256"] == bindings["projected_ordered_rows_sha256"]
         and exact["counts"]["complete_rows"] == M
         and proposal["negative_row_count"] == len(exact["negative_row_indices"]) == 46
         and proposal["all_rows_exactly_feasible"] is False
         and exact["all_rows_exactly_feasible"] is False
         and proposal["original_R4_pass"] is True
         and post["original_full196_radius"]["original_R4_pass"] is True
         and post["same_linear_domain_and_radius_admitted"] is False
         and post["rounded_F32_candidate_created"] is False
         and post["actual_Actor_value_OOS_or_deployment_qualified"] is False,
         "original negative inner posterior retained; no retrospective planning pass")
    need(all(((word>>52)&2047)!=2047 for (word,) in struct.iter_unpack("<Q",x)),
         "all actual final absolute Q words finite")
    count["native_endpoint_bindings_completed"] = 1
    count["native_endpoint_source_finite_words_checked"] = D
    return x, {
        "native_scientific_key":NATIVE_KEY,"actual_reproduction_execution_key":EXECUTION_KEY,
        "actual_reproduction_attempt":2,"native_protocol":pin(raw["NATIVE_PROTOCOL.json"]),
        "native_RESULT":pin(raw["NATIVE_RESULT.json"]),"native_POSTCHECK":pin(raw["NATIVE_POSTCHECK.json"]),
        "unique_final_object":final_pin,"point_x":pin(x),"lambda":pin(lambdas),
        "native_point_is_absolute_Q147":True,"native_continuous_posterior":post,
        "original_wire_bindings":bindings,"upstream_common_report":data_binding["original_common_report"],
        "upstream_terminal_fields_checked":checks,
        "same_shared_admission":pin(raw["SHARED_NATIVE_ADMISSION.json"]),
        "inherited_first_round_state":pin(seed_state),"historical_and_reproduction_costs":costs,
        "new_native_or_projection_postcheck_calls":0,"new_saved_native_codec_decodes":0,
        "native_planning_RESULT_will_not_be_modified":True,
        "original_R1_RN32_candidate_and_reject_unchanged":True,
        "authenticated_production_owner_or_NDU_admission":False,
    }, seed_state
