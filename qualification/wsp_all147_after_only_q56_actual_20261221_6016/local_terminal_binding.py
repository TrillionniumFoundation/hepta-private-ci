"""Bind an already completed local all147 run; no target arithmetic or import."""
import hashlib
import io
import json
import zipfile


def need(ok, message):
    if not ok:
        raise ValueError(message)


def same(left, right, message):
    need(left["bytes"] == right["bytes"] and left["sha256"] == right["sha256"], message)


def bind_local_completion(config, checked):
    """Every existing raw artifact is byte checked before old inverse inputs."""
    pins = config["current_files"]
    need(len(pins) == 37 and "RAW_EVIDENCE_MANIFEST.json" in pins, "36 files and manifest")
    raw = {name: checked(pin) for name, pin in pins.items()}
    manifest = json.loads(raw["RAW_EVIDENCE_MANIFEST.json"])
    rows = manifest["files"]
    need(len(rows) == 36 and len({r["path"] for r in rows}) == 36, "full original manifest")
    need(set(r["path"] for r in rows) == set(raw) - {"RAW_EVIDENCE_MANIFEST.json"}, "exact original inventory")
    for row in rows:
        same(row, pins[row["path"]], "original raw artifact identity")
    need(sum(r["bytes"] for r in rows) == 19619955, "original physical byte total")
    original = {name: json.loads(raw[name]) for name in
                ("PROCESS_RECEIPT.json", "CLAIM.json", "CHILD_STARTED.json",
                 "LAUNCH_INTENT.json", "COLLECTION_INDEX.json",
                 "ENTRY_COLLECTION_RECEIPT.json", "CLOUD_SOURCE_RESULT.json")}
    process, claim, started, intent = (original[n] for n in
        ("PROCESS_RECEIPT.json", "CLAIM.json", "CHILD_STARTED.json", "LAUNCH_INTENT.json"))
    key = "wsp601614-all147-local-fallback-20261221-v1"
    science = "wsp601614-old33-all147-shared-preimages-20261221-v1"
    need(all(x["outer_execution_key"] == key for x in (process, claim, started, intent)),
         "one original local execution identity")
    need(process["scientific_key"] == claim["scientific_key"] == science and
         process["Popen_attempts"] == 1 and process["child_returncode"] == 0 and
         process["raw_wait4_status"] == 0 and process["overall_passed"] is True and
         process["unknown_launch_or_terminal_outcome"] is False and
         process["flags"] == {"kill_requested": False, "stream_overflow": False, "timed_out": False} and
         process["errors"] == [] and process["all_ending_bytes_unchanged"] is True and
         process["after_only_Q56_comparison_calls"] == 0 and
         process["automatic_retry"] is False and
         process["child_pid"] == started["child_pid"], "actual wait4 terminal, not launch inference")
    need(claim["launches_permitted"] == intent["Popen_attempts_permitted"] == 1 and
         claim["physical_venue"] == "selected_local_single_child" and
         claim["prior_cloud_PUT_effects"] == "UNKNOWN" and
         claim["prior_cloud_business_state"] == "RECONCILIATION_REQUIRED" and
         process["original_cloud_unknown_is_not_reclassified"] is True and
         process["original_cloud_mutations"] == 0, "old cloud uncertainty preserved")
    control = config["current_control"]
    protocol = json.loads(checked(control["protocol"]))
    envelope = json.loads(checked(control["envelope"]))
    request = json.loads(checked(control["request"]))
    tool = json.loads(checked(control["root_tool"]))
    need(process["protocol_sha256"] == claim["protocol_sha256"] == control["protocol"]["sha256"] and
         process["envelope_sha256"] == claim["envelope_sha256"] == control["envelope"]["sha256"],
         "actual protocol and envelope full bytes")
    need(envelope["outer_execution_key"] == key and envelope["scientific_key"] == science and
         envelope["Popen_calls_max"] == 1 and envelope["child_argv"] == intent["child_argv"],
         "frozen local entry and one child")
    need(tool["request"] == request and tool["initial"]["chunk_id"] == "90ed58" and
         tool["initial"]["session_id"] == 7030 and tool["terminal"]["chunk_id"] == "e6f17b" and
         tool["terminal"]["exit_code"] == 0, "original outer tool terminal")
    terminal = json.loads(tool["terminal"]["output"])
    need(terminal["overall_passed"] is True and terminal["child_returncode"] == 0 and
         terminal["new_child_launch_attempts"] == 1 and terminal["outer_execution_key"] == key and
         terminal["unknown_launch_or_terminal_outcome"] is False and
         terminal["retained_files"] == 36 and terminal["physical_raw_bytes"] == 19619955,
         "original complete parent output")
    same(terminal["manifest"], pins["RAW_EVIDENCE_MANIFEST.json"], "outer terminal / manifest")
    index = original["COLLECTION_INDEX.json"]
    need(len(index["parts"]) == 4 and len(index["files"]) == 23 and
         index["raw_bytes"] == 9786531 and
         process["collection"]["all_collected_members_equal"] is True and
         process["collection"]["parts"] == 4 and process["collection"]["raw_members"] == 23 and
         process["collection"]["raw_bytes"] == 9786531 and
         process["collection"]["index_sha256"] == pins["COLLECTION_INDEX.json"]["sha256"],
         "original four-part collection identity")
    expected = {}
    for row in index["files"]:
        need(row["path"] not in expected and row["path"] in raw, "unique safe retained member")
        same(row, pins[row["path"]], "collection member versus raw inventory")
        expected[row["path"]] = row
    seen, total = set(), 0
    for part_index, part in enumerate(index["parts"]):
        same(part, pins[part["path"]], "whole original ZIP part")
        with zipfile.ZipFile(io.BytesIO(raw[part["path"]])) as archive:
            names = archive.namelist()
            need(len(names) == len(set(names)) == part["original_members"], "unique complete ZIP members")
            for name in names:
                need(name in expected and name not in seen and expected[name]["part"] == part_index,
                     "retained member and assigned part")
                info = archive.getinfo(name)
                need(info.file_size == expected[name]["bytes"] and info.file_size <= 4194304,
                     "declared bounded ZIP member")
                data = archive.read(name)
                need(data == raw[name], "original archived member equals full retained bytes")
                seen.add(name)
                total += len(data)
    need(seen == set(expected) and total == 9786531, "complete raw collection, not sparse sizes")
    source = original["CLOUD_SOURCE_RESULT.json"]
    collection = original["ENTRY_COLLECTION_RECEIPT.json"]
    need(source["schema"] == "hepta.shared147.local-parent-compatibility-completion.v1" and
         source["is_cloud_receipt"] is False and source["normal_provider_attestation"] is False and
         source["original_cloud_PUT_effects"] == "UNKNOWN" and
         source["original_cloud_business_state"] == "RECONCILIATION_REQUIRED" and
         source["outer_execution_key"] == key and
         collection["independent_local_parent_terminal_still_required"] is True,
         "local compatibility metadata does not assert cloud terminal")
    outputs = {
        "worker": pins["scientific/RESULT.json"],
        "entry": pins["entry/ENTRY_RECEIPT.json"],
        "compiled": pins["scientific/ALL147_INVERSE_RESULT.json"],
        "admission": pins["scientific/ADMISSION.json"],
        "geometry": pins["scientific/GEOMETRY_DOMAINS.json"],
        "collection": pins["ENTRY_COLLECTION_RECEIPT.json"],
        "source": pins["CLOUD_SOURCE_RESULT.json"]}
    return protocol, outputs, {
        "schema": "hepta.shared147.after-only-local-completion-binding.v1",
        "local_outer_key": key, "scientific_key": science,
        "original_terminal_chunk": "e6f17b", "original_session_id": 7030,
        "actual_Popen_attempts": 1, "actual_raw_wait4_status": 0,
        "original_raw_files": 36, "original_raw_bytes": 19619955,
        "original_parts": 4, "original_members": 23, "original_member_bytes": total,
        "full_actual_local_completion_bound_before_reference_read": True,
        "provider_attestation_claimed": False, "old_cloud_unknown_reclassified": False,
        "new_inverse_or_head_or_native_or_DP_calls": 0}
