"""Strict same-byte readers for the saved TRAIN event adapter.

This module has no filesystem API, model import, or work on import. A separately
reviewed launcher must pin the entire binding and its cited trusted receipts.
Passing this pure component's checks does not establish a trusted job terminal.
"""
import gzip
import hashlib
import io
import json
from fractions import Fraction as F

import antichain_exact as ae
import source_graph as sg

WORLDS = tuple(f"{i:04}" for i in range(128))
EXPECTED_TICKS = (128, 124, 122, 130, 184, 298, 400)
ORIGINS_PIN = {"bytes": 78787, "sha256": "942816856374d97e30144240fe77b2a0724535a17313fb536a66a9f8ab2c0f08"}
MAX_INPUT_FILE = 32 << 20
MAX_ALL_INPUTS = 64 << 20
EVENT_NAMES = {f"worlds/{w}.{ext}" for w in WORLDS for ext in ("json.gz", "fees.json")}
EVENT_NAMES |= {f"actions/{w}.e6_actions.npy" for w in WORLDS}
BASE_NAMES = {f"baseline/{w}.json" for w in WORLDS} | {"POOLED_BASELINE.json"}
ROW_NAMES = {f"thresholds/{w}.jsonl.gz" for w in WORLDS}
META_NAMES = {"EVENT_PACKAGE_MANIFEST.json", "THRESHOLD_ROWS_MANIFEST.json", "THRESHOLD_RESULT.json"}
INPUT_NAMES = EVENT_NAMES | BASE_NAMES | ROW_NAMES | META_NAMES
need = sg.need


def pin(raw):
    need(type(raw) is bytes, "EXACT_BYTES_REQUIRED")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check_pin(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 <= value["bytes"] <= MAX_ALL_INPUTS
         and type(value["sha256"]) is str and len(value["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in value["sha256"]), "EXACT_IDENTITY_SCHEMA")
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def document(raw, maximum=MAX_INPUT_FILE):
    need(type(raw) is bytes and len(raw) <= maximum, "DOCUMENT_BYTE_CAP")
    return sg.strict_json(raw)


def rational_text(text, bits=ae.LOCAL_BITS):
    need(type(text) is str and 1 <= len(text) <= 100000, "CANONICAL_FRACTION_TEXT")
    try:
        out = F(text)
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError("FRACTION_PARSE") from error
    need(str(out) == text, "REDUCED_FRACTION_TEXT")
    return ae.bounded(out, bits)


def rational_object(value, bits=ae.LOCAL_BITS):
    need(type(value) is dict and set(value) == {"numerator", "denominator"}, "FRACTION_OBJECT")
    n, d = value["numerator"], value["denominator"]
    need(type(n) is str and type(d) is str and 1 <= len(n) <= 100000
         and 1 <= len(d) <= 100000, "FRACTION_DECIMAL_STRINGS")
    try:
        ni, di = int(n), int(d)
    except ValueError as error:
        raise ValueError("FRACTION_DECIMAL_PARSE") from error
    need(str(ni) == n and str(di) == d and di > 0, "CANONICAL_DECIMAL_INTEGERS")
    out = ae.bounded(F(ni, di), bits)
    need(out.numerator == ni and out.denominator == di, "REDUCED_FRACTION_OBJECT")
    return out


def decompress(raw, maximum):
    need(type(raw) is bytes and len(raw) <= MAX_INPUT_FILE, "GZIP_SOURCE_CAP")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        out = stream.read(maximum + 1)
        need(len(out) <= maximum and stream.read(1) == b"", "GZIP_DECODED_CAP")
    return out


def row_records(raw, expected, counts):
    need(type(expected) is dict and set(expected) == {"bytes", "sha256", "row_count", "decoded_identity"},
         "ROW_MEMBER_MANIFEST_FIELDS")
    need(pin(raw) == check_pin({k: expected[k] for k in ("bytes", "sha256")}), "ROW_COMPRESSED_IDENTITY")
    need(type(expected["row_count"]) is int and 1 <= expected["row_count"] <= sg.MAX_PHYSICAL,
         "ROW_COUNT_EXTENT")
    decoded = decompress(raw, 8 << 20)
    need(pin(decoded) == check_pin(expected["decoded_identity"]), "ROW_DECODED_IDENTITY")
    lines = decoded.splitlines(keepends=True)
    need(len(lines) == expected["row_count"] and all(x.endswith(b"\n") and len(x) <= 1 << 20 for x in lines),
         "COMPLETE_BOUNDED_JSONL")
    rows = [document(line, 1 << 20) for line in lines]
    counts["threshold_row_files_decoded"] += 1
    counts["threshold_records_decoded"] += len(rows)
    counts["threshold_decoded_bytes"] += len(decoded)
    return rows


def graph_from_three(world_raw, fees_raw, action_raw, counts):
    decoded = decompress(world_raw, sg.MAX_DECOMPRESSED_WORLD)
    world = document(decoded)
    need(type(world) is dict and type(world.get("states")) is list, "WORLD_STATE_AXIS")
    actions = sg.actions_npy(action_raw, len(world["states"]))
    counts["standalone_action_arrays_decoded"] += 1
    counts["action_words_decoded"] += len(actions)
    graph = sg.parse_world(world, actions, counts)
    counts["world_gzip_decodes"] += 1
    fees = document(fees_raw)
    counts["fee_json_decodes"] += 1
    graph = sg.augment(graph, fees, counts)
    counts["complete_graphs_restored"] += 1
    return graph


def verify_inputs(inputs, binding_raw, origins_raw, counts):
    """Check fixed identities. The outer launcher separately authenticates binding."""
    need(type(inputs) is dict and set(inputs) == INPUT_NAMES and len(inputs) == 644,
         "EXACT_644_MEMBER_INPUT_SCOPE")
    need(pin(origins_raw) == ORIGINS_PIN, "FROZEN_KNOWN_ORIGINS")
    origins = document(origins_raw)
    binding = document(binding_raw, 2 << 20)
    need(type(binding) is dict and set(binding) == {"schema", "files", "threshold_source_bundle",
         "threshold_entrypoint", "threshold_data_archive", "threshold_data_manifest", "provenance_references"}
         and binding["schema"] == "hepta.e6.event-adapter.input-binding.v1", "FROZEN_BINDING_SCHEMA")
    refs = binding["provenance_references"]
    need(type(refs) is dict and set(refs) == {"threshold_trusted_terminal", "threshold_collection_receipt",
         "event_pack_trusted_terminal", "event_pack_receipt"}, "INDEPENDENT_RECEIPT_REFERENCES")
    for identity in list(refs.values()) + [binding[k] for k in
            ("threshold_source_bundle", "threshold_entrypoint", "threshold_data_archive", "threshold_data_manifest")]:
        check_pin(identity)
    expected = binding["files"]
    need(type(expected) is dict and set(expected) == INPUT_NAMES, "BINDING_FULL_FILE_SET")
    frozen, total = {}, 0
    for name in sorted(INPUT_NAMES):
        raw = inputs[name]
        need(type(raw) is bytes and len(raw) <= MAX_INPUT_FILE, "BOUNDED_IMMUTABLE_INPUT")
        need(pin(raw) == check_pin(expected[name]), "FROZEN_INPUT_IDENTITY:" + name)
        total += len(raw)
        need(total <= MAX_ALL_INPUTS, "TOTAL_INPUT_BYTE_CAP")
        frozen[name] = raw
        counts["same_byte_inputs_verified_before"] += 1
    need(origins["world_ids"] == list(WORLDS) and set(origins["baselines"]) == BASE_NAMES,
         "KNOWN_ORIGIN_AXES")
    for name in BASE_NAMES:
        need(pin(frozen[name]) == origins["baselines"][name], "ORIGINAL_SAVED_BASELINE:" + name)
    counts["saved_baseline_byte_identities_verified"] += len(BASE_NAMES)
    return frozen, binding, origins


def package_contract(inputs, binding, origins, counts):
    package = document(inputs["EVENT_PACKAGE_MANIFEST.json"], 2 << 20)
    need(type(package) is dict and package.get("schema") == "hepta.e6.saved-train-event-input-package.v1"
         and package.get("world_ids") == list(WORLDS) and package.get("payload_count") == 384
         and type(package.get("payload_count")) is int, "EVENT_PACKAGE_SCOPE")
    need(package.get("input_index") == origins["original_input_index"]
         and canonical(package.get("original_input_files")) == canonical(origins["original_train_members"]),
         "ORIGINAL_384_TRAIN_IDENTITIES")
    need(package.get("extracted_only_npz_member") == "e6_actions.npy"
         and package.get("contains_selection_or_test") is False
         and package.get("contains_decoded_other_six_arrays") is False, "ACTION_ONLY_PACKAGE_SCOPE")
    records = package.get("files")
    need(type(records) is dict and set(records) == EVENT_NAMES, "COMPLETE_EVENT_PACKAGE_MEMBERS")
    original = origins["original_train_members"]
    for world in WORLDS:
        for ext in ("json.gz", "fees.json"):
            name = f"worlds/{world}.{ext}"
            source = f"phases/train/worlds/{world}.{ext}"
            entry = records[name]
            need(type(entry) is dict and set(entry) == {"identity", "original_source",
                 "original_source_identity", "transformation"} and entry["original_source"] == source
                 and entry["transformation"] == "raw_byte_copy"
                 and check_pin(entry["identity"]) == original[source] == check_pin(entry["original_source_identity"])
                 and pin(inputs[name]) == entry["identity"], "RAW_WORLD_FEE_COPY_IDENTITY")
        name, source = f"actions/{world}.e6_actions.npy", f"phases/train/worlds/{world}.npz"
        entry = records[name]
        need(type(entry) is dict and set(entry) == {"identity", "original_source", "original_source_identity",
             "transformation", "member", "member_crc32", "compression", "npy_header",
             "npz_members_opened", "other_npz_members_decompressed"}
             and entry["original_source"] == source and check_pin(entry["original_source_identity"]) == original[source]
             and entry["transformation"] == "exact_original_npy_member_extraction"
             and entry["member"] == "e6_actions.npy"
             and type(entry["npz_members_opened"]) is int and entry["npz_members_opened"] == 1
             and type(entry["other_npz_members_decompressed"]) is int
             and entry["other_npz_members_decompressed"] == 0
             and pin(inputs[name]) == check_pin(entry["identity"]), "ORIGINAL_ACTION_EXTRACTION_CHAIN")
    counts["package_payload_provenance_links"] += 384
    manifest = document(inputs["THRESHOLD_ROWS_MANIFEST.json"], 2 << 20)
    result = document(inputs["THRESHOLD_RESULT.json"], 8 << 20)
    need(type(manifest) is dict and manifest.get("schema") == "hepta.e6.threshold-row-results.v1"
         and manifest.get("status") == "complete_arithmetic_scan"
         and type(manifest.get("worlds")) is int and manifest["worlds"] == 128
         and type(manifest.get("physical_rows")) is int and manifest["physical_rows"] == 1386
         and manifest.get("rank_unproved_is_not_reclassified_as_false") is True
         and manifest.get("full_domain_policy_PMF_or_quality_evaluated") is False,
         "THRESHOLD_ROWS_MANIFEST_SCOPE")
    row_files = manifest.get("files")
    need(type(row_files) is dict and set(row_files) == {f"rows/{w}.jsonl.gz" for w in WORLDS},
         "EXACT_128_THRESHOLD_ROW_GROUPS")
    need(manifest.get("fraction_encoding") == "objects with decimal numerator and denominator strings",
         "THRESHOLD_FRACTION_WIRE")
    need(type(result) is dict and result.get("schema") == "hepta.e6.saved-threshold-colab.result.v1"
         and result.get("passed") is True and result.get("task_id") == manifest.get("task_id")
         and result.get("row_output_manifest") == pin(inputs["THRESHOLD_ROWS_MANIFEST.json"])
         and result.get("source_and_read_inputs_after_equal") is True
         and type(result.get("after_errors")) is dict and not result["after_errors"],
         "COMPLETE_THRESHOLD_RESULT_AND_AFTER")
    before, after = result.get("source_and_read_inputs_before"), result.get("source_and_read_inputs_after")
    need(type(before) is dict and bool(before) and type(after) is dict
         and canonical(before) == canonical(after), "THRESHOLD_BEFORE_AFTER_IDENTITIES")
    for identity in before.values():
        check_pin(identity)
    for owner, keys in ((result, ("actual_executed_source", "source_bundle", "data_archive", "data_manifest")),
                        (manifest, ("source_bundle", "data_input_archive"))):
        for key in keys:
            check_pin(owner[key])
    need(result.get("actual_executed_source") == binding["threshold_entrypoint"]
         and result.get("source_bundle") == manifest.get("source_bundle") == binding["threshold_source_bundle"]
         and result.get("data_archive") == manifest.get("data_input_archive") == binding["threshold_data_archive"]
         and result.get("data_manifest") == binding["threshold_data_manifest"],
         "FROZEN_THRESHOLD_EXECUTION_SOURCE_AND_INPUT_CHAIN")
    for name in ("new_worlds", "new_graphs_or_PMFs", "model_calls", "Core_calls", "native_calls",
                 "TEST_queries", "parameter_writes"):
        need(type(result.get(name)) is int and result[name] == 0, "THRESHOLD_NO_EXTRA_WORK")
    need(result.get("quality_evaluated") is False and result.get("adoption_authorized") is False,
         "THRESHOLD_HAS_NO_ADOPTION_AUTHORITY")
    for key, expected in (("tiny_inverse", 93), ("tiny_rank", 32)):
        tiny = result.get(key)
        need(type(tiny) is dict and tiny.get("passed") is True
             and type(tiny.get("api_requests")) is int and tiny["api_requests"] == expected,
             "RECORDED_THRESHOLD_COMPONENT_QUALIFICATIONS")
    summary = result.get("summary")
    need(type(summary) is dict and summary.get("schema") == "hepta.e6.fixed-U4-exact-stopping-threshold-scan.v1"
         and summary.get("input_and_exact_arithmetic_passed") is True
         and type(summary.get("worlds")) is int and summary["worlds"] == 128
         and type(summary.get("physical_rows")) is int and summary["physical_rows"] == 1386
         and type(summary.get("positive_rows_by_tick")) is list
         and all(type(x) is int for x in summary["positive_rows_by_tick"])
         and summary["positive_rows_by_tick"] == list(EXPECTED_TICKS), "THRESHOLD_DATA_SCOPE")
    exponent = summary.get("scale_exponent")
    need(type(exponent) is int and 0 <= exponent <= 1020, "COMMON_BINARY64_SCALE")
    maximum = summary.get("maximum_parameter_word")
    need(type(maximum) is int and maximum == (exponent + 1026) << 52
         and summary.get("maximum_parameter_word_hex") == f"{maximum:016x}"
         and summary.get("scale_word_hex") == f"{(exponent + 1023) << 52:016x}", "FIXED_8A_WORD_DOMAIN")
    for key in ("new_BLAS_or_hidden_calls", "direct_threshold_search_queries", "bisection_search_queries",
                "new_graphs_or_PMFs", "new_evaluation_worlds", "parameter_writes"):
        need(type(summary.get(key)) is int and summary[key] == 0, "NO_UNDECLARED_THRESHOLD_WORK")
    for key in ("new_NumPy_candidate_equivalence", "candidate_selected", "quality_evaluated", "adoption_authorized"):
        need(summary.get(key) is False, "THRESHOLD_SCOPE_BOUNDARY")
    need(type(summary.get("all_old_support_continuation_ranks_proved")) is bool
         and type(summary.get("unproved_rank_rows")) is list, "RECORDED_RANK_SCOPE")
    return summary, row_files

