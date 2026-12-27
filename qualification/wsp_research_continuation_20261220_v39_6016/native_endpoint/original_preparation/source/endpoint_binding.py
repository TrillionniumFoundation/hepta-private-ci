"""Read-only binding of the one complete native sweep's last original output.

No native call, oracle, matrix decoding, candidate selection, or model import.
The reviewed protocol freezes every upstream original and carrier-specific
terminal field. These are provenance checks, not a replacement for collection.
"""
import hashlib
import json
import struct
import zipfile
from io import BytesIO
from pathlib import PurePosixPath

NATIVE_KEY = "wsp601614-q147-native-fixed-sweep-20261220-v1"
ENDPOINT_NAME = "native_outputs/26.bin"
ENDPOINT_BYTES = 129224
D, M, CALLS = 147, 13459, 27
CORE_MEMBERS = {
    "FINAL_NATIVE_OUTPUT.bin", "NATIVE_RESULT.json", "NATIVE_POSTCHECK.json",
    "NATIVE_CALL_RESULTS.json", "NATIVE_PACK_MANIFEST.json", "NATIVE_DATA_BINDING.json",
    "NATIVE_PROTOCOL.json", "NATIVE_SOURCE_MANIFEST.json", "SHARED_NATIVE_ADMISSION.json",
    "ENDPOINT_EXTRACTION_RECEIPT.json",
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

def bind(raw_zip, protocol, count, budget):
    budget("before_native_endpoint_binding", 0)
    need(count.get("native_endpoint_bindings_started", 0) == 0, "one original endpoint binding")
    count["native_endpoint_bindings_started"] = 1
    contract = protocol["native_endpoint_binding"]
    need(type(contract) is dict and contract["native_scientific_key"] == NATIVE_KEY
         and contract["selected_object"] == ENDPOINT_NAME
         and contract["selected_call_ordinal"] == 26
         and contract["endpoint_is_absolute_Q147"] is True
         and contract["earlier_iterate_selection_allowed"] is False,
         "only the unique final absolute point")
    member_pins = contract["member_pins"]
    terminal_names = set(contract["terminal_original_members"])
    need(terminal_names and len(terminal_names) <= 6
         and set(member_pins) == CORE_MEMBERS | terminal_names
         and not CORE_MEMBERS.intersection(terminal_names), "all declared original evidence roles")
    with zipfile.ZipFile(BytesIO(raw_zip)) as archive:
        infos = archive.infolist()
        need(len(infos) == len(member_pins) and set(archive.namelist()) == set(member_pins),
             "exact complete evidence archive members")
        need(all(not info.is_dir() and info.file_size <= 1 << 20
                 and PurePosixPath(info.filename).name == info.filename
                 and info.filename not in (".", "..") for info in infos)
             and sum(info.file_size for info in infos) <= 2 << 20,
             "bounded flat evidence expansion")
        raw = {info.filename: archive.read(info.filename) for info in infos}
    for name, item in member_pins.items():
        need(same_pin(raw[name], item), "whole original evidence SHA: " + name)
    docs = {name: parse(value) for name, value in raw.items() if name.endswith(".json")}

    # The exact paths are frozen only after the real carrier and original
    # receipts exist. No observation is synthesized or inferred from absence.
    required = {"actual_child_exit_zero": 0, "actual_parent_exit_zero": 0,
                "actual_timeout_false": False, "actual_collection_complete": True}
    checks = contract["terminal_checks"]
    need(type(checks) is list and len(checks) == len(required)
         and {item["role"] for item in checks} == set(required), "all actual terminal roles")
    for item in checks:
        expected = required[item["role"]]
        need(item["member"] in terminal_names and item["member"] in docs
             and type(item["expected"]) is type(expected) and item["expected"] == expected,
             "terminal observation in an immutable original")
        observed = get_path(docs[item["member"]], item["path"])
        need(type(observed) is type(expected) and observed == expected,
             "actual completed carrier observation: " + item["role"])

    result = docs["NATIVE_RESULT.json"]
    post = docs["NATIVE_POSTCHECK.json"]
    calls = docs["NATIVE_CALL_RESULTS.json"]
    pack = docs["NATIVE_PACK_MANIFEST.json"]
    native_protocol = docs["NATIVE_PROTOCOL.json"]
    admission = docs["SHARED_NATIVE_ADMISSION.json"]
    data_binding = docs["NATIVE_DATA_BINDING.json"]
    sources = docs["NATIVE_SOURCE_MANIFEST.json"]
    native_protocol_sha = pin(raw["NATIVE_PROTOCOL.json"])["sha256"]
    need(result["schema"] == "hepta.q147-native-single-sweep.result.v1"
         and result["scientific_key"] == NATIVE_KEY
         and result["execution_completed"] is True and result["scientific_steps_completed"] is True
         and result["evidence_complete"] is True and result["resource_gate_passed"] is True
         and type(result["exit_code"]) is int and result["exit_code"] == 0
         and result["protocol_sha256"] == native_protocol_sha,
         "completed original sweep and exact postcheck, not merely a final file")
    need(result["model_checkpoints_created"] == 0 and result["quality_or_production_admission"] is False
         and result["input_and_source_bytes_preserved"] is True
         and result["host_profile_preserved"] is True
         and result["forbidden_action_attempts"] == [], "unchanged original native scope")
    need(native_protocol["schema"] == "hepta.q147-native-single-sweep.protocol.v1"
         and native_protocol["scientific_key"] == NATIVE_KEY
         and native_protocol["target_calls"] == 27 and native_protocol["sweeps"] == 1
         and native_protocol["dimension"] == D and native_protocol["rows"] == M,
         "unchanged original finite schedule")
    required_counts = {"native_proposer_sweeps_started": 1, "native_proposer_sweeps_completed": 1,
                       "target_call_intents": 27, "target_calls_returned": 27,
                       "verified_row_attempts": M, "verified_row_commits": M,
                       "continuous_parameter_proposals_returned": 1,
                       "whole_model_candidates_created": 0}
    need(all(result["native_counts"].get(key) == value for key, value in required_counts.items())
         and calls["counts"] == result["native_counts"] and calls["complete_sweep"] is True,
         "one complete actual sweep without a preexisting F32 candidate")
    need(result["counts"]["exact_postcheck_intents"] == result["counts"]["exact_postchecks_returned"] == 1
         and result["counts"]["model_checkpoints_created"] == 0,
         "original postcheck used once; not repeated by this consumer")
    need(same_pin(raw["NATIVE_PACK_MANIFEST.json"], result["pack_manifest"])
         and pack["all_objects_complete"] is True and pack["completed_objects"] == 55
         and pack["expected_objects"] == 55 and pack["actual_raw_bytes"] == 29003840
         and pack["compression"] == "none", "full original evidence stream commitment")
    objects = pack["objects"]
    expected_paths = [name for i in range(27)
                      for name in ("native_inputs/%02d.wire" % i, "native_outputs/%02d.bin" % i)]
    expected_paths.append("exact/all_slacks.signed3200le")
    need([item["path"] for item in objects] == expected_paths, "all original objects in original order")
    final_pin = objects[53]
    endpoint = raw["FINAL_NATIVE_OUTPUT.bin"]
    need(final_pin["path"] == ENDPOINT_NAME and len(endpoint) == ENDPOINT_BYTES
         and same_pin(endpoint, final_pin), "exact unique final output bytes")
    extract = docs["ENDPOINT_EXTRACTION_RECEIPT.json"]
    need(extract["schema"] == "hepta.q147-native-final-object-extraction.v1"
         and extract["source_pack_manifest"] == pin(raw["NATIVE_PACK_MANIFEST.json"])
         and extract["object"] == final_pin
         and extract["complete_source_parts_verified"] is True
         and extract["extracted_object"] == pin(endpoint)
         and extract["numeric_or_native_calls"] == 0,
         "reviewed byte-only extraction from complete saved parts")
    source_parts = {item["path"]: item for item in pack["parts"]}
    used = {item["artifact"] for item in final_pin["segments"]}
    need(extract["verified_parts"] == [source_parts[name] for name in sorted(used)],
         "extraction records the complete parts, not sparse extent or a range-only hash")
    need(sum(item["bytes"] for item in final_pin["segments"]) == len(endpoint),
         "complete final-object segments")

    ordered_calls = calls["calls"]
    need(len(ordered_calls) == 27, "all 27 original call receipts")
    previous = "0" * 64
    for ordinal, call in enumerate(ordered_calls):
        first = ordinal * 512
        n = min(512, M - first)
        need(call["ordinal"] == ordinal and call["global_first_row"] == first
             and call["block_rows"] == n and call["attempted_rows"] == call["committed_rows"] == n
             and call["full_u64_return"] == call["ABI_status_high32"] == call["Core_status_low32"] == 0
             and call["actual_state_and_complete_lambda_admitted"] is True
             and call["previous_actual_output_sha256"] == previous
             and call["output"] == objects[2 * ordinal + 1]
             and call["input"] == objects[2 * ordinal], "original complete call chain")
        previous = call["output"]["sha256"]
    final_call = ordered_calls[-1]
    expected_header = [int.from_bytes(b"HDCOUT01", "little"), 1, 0, 0, D, M,
                       147, 13312, 0, 1, 13312, 147, 147, 0, 1, (1 << 64) - 1]
    need(list(struct.unpack_from("<16Q", endpoint)) == expected_header,
         "exact final metadata, cursor and failure sentinel")
    original_input_header = bytes.fromhex(final_call["expected_header_hex"])
    need(len(original_input_header) == 384 and endpoint[128:384] == original_input_header[128:384],
         "all eight actual bindings unchanged")
    bindings = {role: endpoint[128 + 32*i:160 + 32*i].hex() for i, role in enumerate(BINDING_ROLES)}
    x = endpoint[384:384 + D * 8]
    lambdas = endpoint[384 + D * 8:384 + (D + M) * 8]
    proposal = result["proposal"]
    need(proposal["complete_native_sweep"] is True and proposal["complete_exact_posterior_check"] is True
         and proposal["last_actual_output_sha256"] == pin(endpoint)["sha256"]
         and proposal["point_x_sha256"] == pin(x)["sha256"]
         and proposal["lambda_sha256"] == pin(lambdas)["sha256"], "same saved sole point and lambda")
    need(bindings["run_contract_sha256"] == native_protocol_sha
         and bindings["exact_problem_sha256"] == native_protocol["exact_problem_sha256"]
         and bindings["projected_ordered_rows_sha256"] == native_protocol["native_matrix_sha256"]
         and bindings["preceding_output_sha256"] == final_call["previous_actual_output_sha256"]
         and bindings["current_block_rows_sha256"] == final_call["current_block_rows_sha256"],
         "original program, ordered rows and final predecessor")
    need(bindings["owner_generation_profile_sha256"] ==
         pin(canonical(native_protocol["research_owner_generation_profile"]))["sha256"],
         "same declared research identity without production owner authority")
    need(admission["schema"] == "hepta.q147.common-rows.native-consumption-admission.v1"
         and admission["complete_shared_compilation_succeeded"] is True
         and admission["lossless_native_row_metadata_admission_passed"] is True
         and admission["decode_expectations"] == protocol["shared_decoder_expected"]
         and admission["native_metadata"]["native_matrix_sha256"] == bindings["projected_ordered_rows_sha256"]
         and admission["exact_problem_sha256"] == bindings["exact_problem_sha256"],
         "same actual shared metadata admission and source decoder commitments")
    need(data_binding["shared_admission_sha256"] == pin(raw["SHARED_NATIVE_ADMISSION.json"])["sha256"]
         and data_binding["native_adapter"] == admission["native_metadata"]
         and sources["protocol_sha256"] == native_protocol_sha
         and sources["private_inputs"] == native_protocol["private_inputs"]
         and sources["source_files"] == [native_protocol["source_files"][name]
             for name in sorted(native_protocol["source_files"])]
         and same_pin(raw["SHARED_NATIVE_ADMISSION.json"], native_protocol["private_inputs"]["shared_admission"]),
         "original source/data admission preserved")
    exact = post["projection"]
    need(exact["point_x_sha256"] == pin(x)["sha256"]
         and exact["nonnegative_lambda_sha256"] == pin(lambdas)["sha256"]
         and exact["matrix_sha256"] == bindings["projected_ordered_rows_sha256"]
         and exact["counts"]["complete_rows"] == M,
         "the original exact native posterior refers to this same point")
    need(post["rounded_F32_candidate_created"] is False
         and post["actual_Actor_value_OOS_or_deployment_qualified"] is False
         and proposal["all_rows_exactly_feasible"] == exact["all_rows_exactly_feasible"]
         and proposal["original_R4_pass"] == post["original_full196_radius"]["original_R4_pass"]
         and post["same_linear_domain_and_radius_admitted"] is
             (exact["all_rows_exactly_feasible"] and proposal["original_R4_pass"]),
         "original posterior semantics; false does not prevent this new diagnostic")
    need(all(((word >> 52) & 2047) != 2047 for (word,) in struct.iter_unpack("<Q", x)),
         "all final absolute Q words finite")
    count["native_endpoint_bindings_completed"] = 1
    count["native_endpoint_source_finite_words_checked"] = D
    return x, {
        "native_scientific_key": NATIVE_KEY, "native_protocol": pin(raw["NATIVE_PROTOCOL.json"]),
        "native_RESULT": pin(raw["NATIVE_RESULT.json"]), "native_POSTCHECK": pin(raw["NATIVE_POSTCHECK.json"]),
        "unique_final_object": final_pin, "point_x": pin(x), "lambda": pin(lambdas),
        "native_point_is_absolute_Q147": True, "native_continuous_posterior": post,
        "original_wire_bindings": bindings,
        "upstream_common_report": data_binding["original_common_report"],
        "upstream_terminal_fields_checked": checks, "same_shared_admission": pin(raw["SHARED_NATIVE_ADMISSION.json"]),
        "new_native_or_projection_postcheck_calls": 0,
        "native_planning_RESULT_will_not_be_modified": True,
    }
