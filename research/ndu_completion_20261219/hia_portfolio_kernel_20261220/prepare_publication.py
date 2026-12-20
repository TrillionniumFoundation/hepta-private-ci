#!/usr/bin/env python3
"""Prepare a qualified publication from already retained HIA evidence.

No compiler, solver, native library, network, or cloud job is executed here.
Original JSON is parsed only in Python, whose integers preserve all u64 atoms.
Private recovery inputs are intentionally not part of the public repository.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
SESSIONS = BASE / "private_recovery/session_store"
PUBLICATION = BASE / "publication"
CONTEXT_ID = "ctx-730c8de8bab3429a9e0eac43c4e676e9"
MEASUREMENTS_SHA256 = "f15babaf754511576320c5773b9f893fdef1d02d75fab2b3545ef8de05b1c0f0"
COST_SHA256 = "bc712bbadd3c4755a3f9268f4bbdd4c3fb8c9b305c520c11d9d017b2c9ff8c0e"
EXACT = {
    "originals/canonical_core.json": "db5c924426af7953c5d578fa4409b91270224922d475a62ff0e2d7c57db913d2",
    "originals/context.json": "c670eab7e9a812fc4094a1ef92167732f0777064c3f21c40e7c092a9a1c56108",
    "originals/evaluation_receipt.json": "a366b1b5c583d31ff88bbaab7a7f3bb9a130d4ba736368bdc36e30a3f35c0a7a",
    "originals/native_refinement_evidence.json": "6c284fca4c0ef6217528a6439d3eb200aabf763a0cc9bb96daadc6d7ee49c106",
    "originals/native_image.elf.bin": "31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206",
    "originals/native_object.elf.bin": "b51dfeac0976e64e7f03cba30c667ac942538129c450f0f6eefc18310e258c8c",
}
PRIVATE_TEXT_PATTERN = re.compile(r"/home/[A-Za-z0-9_.-]+(?:/[^\s\"\\]*)?|\b[a-z][0-9]{3}(?:-ts)?\b|\b10(?:\.\d{1,3}){3}\b")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def identity(path: Path) -> dict:
    data = path.read_bytes()
    return {"path": str(path.relative_to(BASE)), "bytes": len(data), "sha256": digest(data)}


def load_session(name: str):
    return json.loads((SESSIONS / (name + ".json")).read_bytes())


def response(value):
    if isinstance(value, dict) and value.get("status") == "fulfilled":
        value = value["value"]
    if isinstance(value, dict) and "response" in value:
        value = value["response"]
    if isinstance(value, dict) and isinstance(value.get("structuredContent"), dict):
        value = value["structuredContent"]
    return value


def write_json(name: str, data) -> Path:
    path = PUBLICATION / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf8"))
    return path


def redacted_text(text: str) -> tuple[str, dict, dict]:
    tokens = sorted(set(PRIVATE_TEXT_PATTERN.findall(text)))
    mapping = {token: f"[PRIVATE_LOCATION_{i + 1}]" for i, token in enumerate(tokens)}
    result = PRIVATE_TEXT_PATTERN.sub(lambda match: mapping[match.group(0)], text)
    recipe = {
        "pattern": PRIVATE_TEXT_PATTERN.pattern,
        "algorithm": "Find distinct regex matches; sort their exact Unicode strings; replace each match simultaneously with [PRIVATE_LOCATION_<one-based-rank>].",
        "distinct_tokens_replaced": len(mapping),
        "match_occurrences_replaced": len(PRIVATE_TEXT_PATTERN.findall(text)),
        "numeric_atoms_reformatted": False,
    }
    return result, recipe, mapping


def sanitized_value(value):
    # The input is a structured tool observation, not an exact server artifact.
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    sanitized, recipe, mapping = redacted_text(text)
    return json.loads(sanitized), recipe, mapping


def main() -> None:
    PUBLICATION.mkdir(exist_ok=True)
    private_maps = {}
    for name, expected in EXACT.items():
        assert identity(BASE / name)["sha256"] == expected, name

    build_path = BASE / "originals/build_receipt.json"
    build = build_path.read_bytes()
    assert digest(build) == "266ae71dae127c9509669388e781317d9dbd524dcba147b14a41574cda210e51"
    sanitized, recipe, mapping = redacted_text(build.decode("utf8"))
    private_maps["build_receipt"] = mapping
    write_json("build_receipt.sanitized.derived.json", {
        "representation": "sanitized derivative; not the exact original artifact",
        "original": identity(build_path),
        "redaction": recipe,
        "sanitized_text_sha256": digest(sanitized.encode("utf8")),
        "sanitized_original_text": sanitized,
    })

    cost_path = BASE / "originals/cost_ledger.json"
    cost_bytes = cost_path.read_bytes()
    assert digest(cost_bytes) == COST_SHA256
    costs = json.loads(cost_bytes)
    all_entries = costs["entries"]
    selected = [row for row in all_entries if row.get("context_id") == CONTEXT_ID]
    omitted = [row for row in all_entries if row.get("context_id") != CONTEXT_ID]
    assert len(selected) == 4 and len(omitted) == 1803
    assert all(row.get("context_id") is None for row in omitted)
    assert sum(int(row["wall_ns"]) for row in selected) == int(costs["context_tool_wall_ns_before_evaluation"])
    keep = {key: value for key, value in costs.items() if key != "entries"}
    keep["entries"] = selected
    write_json("context_costs.filtered.derived.json", {
        "representation": "context-filtered derivative; unrelated null-context history excluded",
        "original": identity(cost_path),
        "filter": {
            "exact_expression": "[entry for entry in original['entries'] if entry.get('context_id') == 'ctx-730c8de8bab3429a9e0eac43c4e676e9']",
            "all_other_top_level_fields": "copied without numeric conversion",
            "original_entry_count": len(all_entries),
            "included_entry_count": len(selected),
            "excluded_entry_count": len(omitted),
            "excluded_entry_context": None,
            "unattributed_history_is_this_study_cost": False,
        },
        "nesting": {
            "preparation_context_tool_wall_ns": costs["context_tool_wall_ns_before_evaluation"],
            "evaluation_wall_ns_through_report": costs["evaluation_wall_ns_through_report"],
            "native_child_wall_ns": costs["native_child_wall_ns"],
            "native_child_is_inside_evaluation_not_an_additional_phase": True,
            "independent_validation_elapsed_seconds_inside_verify": 21.267822598980274,
            "unknown_external_costs_must_not_be_replaced_by_zero": True,
        },
        "filtered_record": keep,
    })

    page_names = ["measurements_worker_report"] + [f"measurements_read_{i}_worker_report" for i in range(1, 4)] + ["measurements_read_4", "measurements_read_5_worker_report", "measurements_read_6_worker_report"]
    prefix = bytearray()
    chunks = []
    retained_page1_args = load_session("measurements_read_1_args")
    retained_page7_args = load_session("measurements_read_7_reread")["arguments"]
    for index, name in enumerate(page_names):
        page = response(load_session(name))["result"]
        assert page["artifact"]["sha256"] == MEASUREMENTS_SHA256
        assert page["encoding"] == "utf8"
        raw = page["content"].encode("utf8")
        assert len(raw) == 65536 and page["next_cursor"]
        if index == 1:
            assert retained_page1_args["cursor"] == chunks[-1]["next_cursor"]
            assert retained_page1_args["artifact"] == page["artifact"]
            assert retained_page1_args["max_bytes"] == 65536
        chunks.append({"index": index, "offset": len(prefix), "bytes": len(raw), "sha256": digest(raw), "next_cursor": page["next_cursor"], "retained_observation": identity(SESSIONS / (name + ".json"))})
        prefix.extend(raw)
    assert retained_page7_args["cursor"] == chunks[-1]["next_cursor"]
    assert retained_page7_args["artifact"]["sha256"] == MEASUREMENTS_SHA256
    assert retained_page7_args["max_bytes"] == 65536
    prefix_path = BASE / "originals/measurements.partial.utf8"
    prefix_path.write_bytes(prefix)
    assert len(prefix) == 458752
    read_request = response(load_session("measurements_read_7"))
    reread = response(load_session("measurements_read_7_reread"))
    read_request, _, private_maps["read_request"] = sanitized_value(read_request)
    reread, _, private_maps["read_observation"] = sanitized_value(reread)
    gap = {
        "representation": "retrieval-status derivative; not a complete measurement artifact",
        "artifact": response(load_session("evaluate_worker_report"))["result"]["measurements"],
        "remote_evaluation_completed": True,
        "original_full_artifact_sha256_verified_locally": False,
        "all_376_remote_per_case_rows_independently_read_back": False,
        "retained_ordered_page_prefix": identity(prefix_path),
        "input_cursor_chain_fully_retained_and_checked": False,
        "input_cursor_edges_explicitly_checked": [
            {"requested_page_index": 1, "previous_page_index": 0, "source": identity(SESSIONS / "measurements_read_1_args.json")},
            {"requested_page_index": 7, "previous_page_index": 6, "source": identity(SESSIONS / "measurements_read_7_reread.json")},
        ],
        "interpage_request_parameter_files_not_independently_retained": [2, 3, 4, 5, 6],
        "ordering_scope": "The collection advanced using returned next_cursor values. The surviving page files preserve the recorded order and each page binds the same artifact digest; only the two listed input-cursor edges can be rechecked against separately retained argument files. No complete independent cursor-chain claim is made.",
        "full_original_byte_count": None,
        "chunks": chunks,
        "unresolved_read": read_request,
        "same_request_followup": reread,
        "observed_process_lookup": "Five range reads and one status read reported FileNotFoundError for the same accepted read job.",
        "handling": "No replacement read job, cursor change, compilation, verification, evaluation, or cloud training was launched after HIA_OPERATION_UNKNOWN. Stop repeated observations and publish only the qualified subset.",
    }
    write_json("measurements_readback_status.derived.json", gap)

    operation_names = [
        ("context", "context_request", "context_response"),
        ("candidate", "candidate_request", "candidate_response"),
        ("core_verify_schema_rejection", "verify_core_request", "verify_core_response"),
        ("core_verify", "verify_core_request_v2", "verify_core_response_v2"),
        ("native_emit", "emit_request", "emit_response"),
        ("native_verify_schema_rejection", "verify_native_request", "verify_native_response"),
        ("encoding_verify_schema_rejection", "verify_encoding_request", "verify_encoding_response"),
        ("native_verify", "verify_native_request_v3", "verify_native_completed"),
        ("evaluate", "evaluate_request", "evaluate_worker_report"),
    ]
    history = []
    for label, request_name, response_name in operation_names:
        raw = {"request": load_session(request_name), "response": response(load_session(response_name))}
        safe, recipe, mapping = sanitized_value(raw)
        private_maps[label] = mapping
        history.append({"operation": label, "original_retained_observations": [identity(SESSIONS / (name + ".json")) for name in (request_name, response_name)], "redaction": recipe, **safe})
    write_json("operations.derived.json", {
        "representation": "structured tool-observation derivative; not byte-identical server artifacts",
        "operations": history,
        "source_and_workload_unchanged_after_rejections": True,
        "schema_rejections": 3,
        "schema_rejection_service_wall_ns": None,
        "adopt_called": False,
        "existing_slot_modified": False,
    })

    error_records = []
    def walk(value, pointer=""):
        if isinstance(value, dict):
            if value.get("isError") is True:
                yield pointer, value
                return
            for key, child in value.items():
                yield from walk(child, pointer + "/" + str(key))
        elif isinstance(value, list):
            for index, child in enumerate(value):
                yield from walk(child, pointer + "/" + str(index))
    for path in sorted(SESSIONS.glob("*.json")):
        for pointer, error in walk(json.loads(path.read_bytes())):
            safe, recipe, mapping = sanitized_value(error)
            private_maps[path.name + pointer] = mapping
            error_records.append({"source": identity(path), "json_pointer": pointer, "redaction": recipe, "observed_error": safe})
    write_json("retained_failures.derived.json", {
        "representation": "available retained error occurrences; overlapping observations are not distinct-attempt counts",
        "all_original_transport_observations_recovered": False,
        "reason": "Some local-only transport pages and the root 376-case readback files were lost when the old temporary worktree disappeared. Retained session-store observations and the six public exact remote artifacts were restored and checked.",
        "error_occurrences": error_records,
    })
    (BASE / "private_recovery/redaction_maps.json").write_bytes((json.dumps(private_maps, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf8"))

    new_paths = [BASE / name for name in EXACT] + sorted(PUBLICATION.glob("*.json"))
    new_paths = [p for p in new_paths if p.name != "PUBLICATION_MANIFEST.json"]
    new_paths += [BASE / name for name in ("prepare_publication.py", "REPORT_ZH.md", ".gitignore") if (BASE / name).exists()]
    for path in new_paths:
        if path.suffix in (".json", ".md", ".py"):
            assert not PRIVATE_TEXT_PATTERN.search(path.read_text()), f"unredacted private location in {path.name}"
    manifest = {
        "schema": "hepta.ndu.hia-kernel-qualified-publication.v1",
        "frozen_input_publication_commit": "5d3443913e617a5de6616fc377854a217db4339b",
        "frozen_input_publication_timing": "after local freeze and proof/evaluation start; not external pre-execution publication",
        "frozen_input_manifest": identity(BASE / "INPUT_MANIFEST.json"),
        "complete_remote_evaluation_receipt_preserved": True,
        "complete_per_case_measurements_readback": False,
        "exact_server_artifact_paths": list(EXACT),
        "private_originals_not_published": [identity(BASE / name) for name in ("originals/build_receipt.json", "originals/cost_ledger.json", "originals/measurements.partial.utf8")],
        "root_376_case_readback_original_files_recovered": False,
        "root_17_state_bridge_is_separate": "../hia_portfolio_bridge_20261220/",
        "files": [identity(path) for path in sorted(new_paths)],
    }
    write_json("PUBLICATION_MANIFEST.json", manifest)
    print(json.dumps({"publication_files_excluding_manifest": len(new_paths), "prefix_bytes": len(prefix), "prefix_sha256": digest(prefix), "retained_error_occurrences_not_unique_attempts": len(error_records)}, sort_keys=True))


if __name__ == "__main__":
    main()
