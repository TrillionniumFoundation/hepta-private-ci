"""Admit two actual public producer profiles; copy only observed bytes."""
from pathlib import Path
from hashlib import sha256
from fresh_io import canonical, parse
from range_encode_common import (
    need, pin, identity, SHA, COMMIT, ORDER, SELECTED_SHA, SAVED_SOURCE_SHA,
    REMAINING_SOURCE_SHA, SAVED_COMMIT, SAVED_ROOT, REMAINING_ROOT,
    archive_authority, member_map, joined_membership)

SAVED_FILES = {
    "RESULT.json", "PROCESS.json", "ARCHIVE_RECEIPT.json", "SOURCE_AFTER.json",
    "FILE_MANIFEST.json", "OUTPUT_INDEX.json", "public/OBSERVED_MANIFEST.json"}
REMAINING_FILES = {
    "PROCESS.json", "READBACK.json", "OUTER_RESULT.json", "ARCHIVE_RECEIPT.json",
    "FILE_MANIFEST.json", "science/CHILD_RESULT.json", "science/SOURCE_AFTER.json",
    "science/window/PROCESS.json", "science/window/OUTPUT_INDEX.json",
    "science/window/DNS_CLASSIFICATION.json",
    "science/window/public/OBSERVED_MANIFEST.json"}
SAVED_KEYS = {
    "schema", "episode_id", "inputs", "private_target_commitment", "preparation_identity",
    "source_selection_sha256", "transport_scope", "new_foundation_forwards",
    "annotations_or_target_paths_in_manifest", "new_saved_data_admission",
    "original_operation_status", "original_preparation_identity",
    "original_result", "original_observed_manifest"}
REMAINING_KEYS = {
    "schema", "episode_id", "inputs", "private_target_commitment", "preparation_identity",
    "source_selection_sha256", "transport_scope", "new_foundation_forwards",
    "annotations_or_target_paths_in_manifest", "original_window_and_codec_source_commit"}

def successful_output(process, index):
    need(process.get("status") == "PASSED" and process.get("error") is None
         and process.get("pending") is None and process.get("finalization_errors") == [],
         "Producer current output completed without finalization errors")
    need(index.get("finalization_errors") == [], "Producer current member index finalized")

def source_and_public(manifest, entry, expected_profile, expected_manifest):
    fields = {"source_profile", "source_manifest_sha256", "source_commit",
              "publication_sha256", "input_binding_sha256"}
    provenance = manifest["preparation_identity"]
    need(type(provenance) is dict and set(provenance) == fields, "Exact actual preparation identity")
    need(provenance == entry["preparation_identity"]
         and provenance["source_profile"] == expected_profile
         and provenance["source_manifest_sha256"] == expected_manifest,
         "Actual new producer profile, never an old prepare success")
    need(COMMIT.fullmatch(provenance["source_commit"]) is not None
         and all(SHA.fullmatch(provenance[k]) is not None for k in
                 ("source_manifest_sha256", "publication_sha256", "input_binding_sha256")),
         "Actual commit and original publication/input pins")



def remaining_source_and_public(manifest, entry, upstream):
    source_and_public(manifest, entry, "natural400.remaining-range-window-source.v3", REMAINING_SOURCE_SHA)
    expected_commit = upstream.get("remaining_published_commit")
    need(type(expected_commit) is str and COMMIT.fullmatch(expected_commit) is not None
         and manifest["preparation_identity"]["source_commit"] == expected_commit,
         "Explicit actual root-published recovery commit is a source pin")

def remaining_recovery_readback(index, value):
    """Pure public metadata checks; the producer/root verify private bytes separately."""
    need(type(index) is int and 1 <= index <= 15, "Fixed remaining index")
    need(value.get("old_failed_window_relabelled") is False,
         "Original failed window never becomes a successful operation")
    names = ("imported_complete_bytes", "imported_partial_bytes", "new_response_bytes",
             "exception_partial_bytes", "complete_cached_fragment_bytes")
    for name in names:
        need(type(value.get(name)) is int and 0 <= value[name] <= 64*1024**2,
             "Exact bounded public byte count: " + name)
    need(value["complete_cached_fragment_bytes"] ==
         value["imported_complete_bytes"] + value["imported_partial_bytes"] +
         value["new_response_bytes"] + value["exception_partial_bytes"],
         "Separately counted original/imported and newly returned bytes")
    if index in (1, 2):
        need(type(value.get("old_paid_actual")) is dict,
             "Actual paid predecessor remains separately reported")
    else:
        need(value.get("old_paid_actual") is None
             and value["imported_complete_bytes"] == value["imported_partial_bytes"] == 0,
             "No invented failed predecessor for unstarted indices")
    need(type(value.get("actual_backoffs")) is int and 0 <= value["actual_backoffs"] <= 6
         and type(value.get("actual_reconnects")) is int
         and value["actual_backoffs"] == value["actual_reconnects"],
         "Each actual bounded reconnect wait retained")
    return {name:value[name] for name in names}


def remaining_dns_readback(index, report, child, readback):
    """Bind only already returned public classifier records; never call the classifier."""
    need(type(index) is int and 1 <= index <= 15, "Fixed DNS schedule index")
    ids = ["D01_temporary_dns", "D02_permanent_dns", "D03_other_url_error"]
    expected = {"phase": "NOT_RUN_OTHER_INDEX", "cases_attempted": 0,
        "top_level_calls_attempted": 0, "top_level_calls_returned": 0,
        "returns_retained": 0, "calls_raised": 0, "raised_records_retained": 0,
        "assertions_passed": 0, "network_calls": 0, "codec_calls": 0, "first_failure": None}
    if index == 1:
        expected.update(phase="PASSED", cases_attempted=3, top_level_calls_attempted=3,
                        top_level_calls_returned=3, returns_retained=3, assertions_passed=3)
    need(type(report) is dict and report.get("schema") == "natural400.range-dns-classification.v1"
         and type(report.get("fixed_selection_index")) is int and report["fixed_selection_index"] == index
         and report.get("case_ids") == ids and report.get("status") == expected["phase"]
         and canonical(report.get("actual")) == canonical(expected),
         "Exact original three-case success at index 1, explicitly unexecuted at indices 2..15")
    records = report.get("records")
    need(type(records) is list and len(records) == (3 if index == 1 else 0),
         "Only the prescribed original DNS records")
    if index == 1:
        need([row.get("request", {}).get("case") for row in records] == ids,
             "Original DNS case order")
    need(canonical(child.get("pure_classification")) == canonical(expected)
         and canonical(readback.get("pure_classification")) == canonical(report)
         and type(child.get("new_pure_calls")) is int
         and type(readback.get("new_pure_calls")) is int
         and child["new_pure_calls"] == readback["new_pure_calls"] == (3 if index == 1 else 0),
         "Original child/readback/classification identities and actual counters agree")
    return {"index": index, "status": report["status"], "actual": expected,
            "classifier_calls_by_encoder": 0}

def admit_one(index, entry, upstream, reader):
    need(type(entry) is dict and set(entry) == {
        "ordinal", "producer_kind", "producer_root", "preparation_identity",
        "files", "normal", "root_success_authority"}, "Exact public producer input, no target capability")
    need(type(entry["ordinal"]) is int and entry["ordinal"] == index, "Fixed original selection order")
    saved = index == 0
    kind = "saved_range_admission" if saved else "new_remaining_range_window"
    root = SAVED_ROOT if saved else REMAINING_ROOT + ("/first_window_%02d_v3" % index)
    need(entry["producer_kind"] == kind and entry["producer_root"] == root,
         "One actual original producer root for each fixed index")
    controls = entry["files"]
    wanted = SAVED_FILES if saved else REMAINING_FILES
    need(type(controls) is dict and set(controls) == wanted, "Only fixed public control files are read")
    loaded, raw = {}, {}
    for name in sorted(wanted):
        body = reader.relative(root, name, controls[name],
            "%02d_%s.original" % (index, name.replace("/", "_")), cap=16*1024**2)
        raw[name] = body
        loaded[name] = parse(body)
    normal = reader.normal(entry["normal"], "%02d" % index)
    authority = archive_authority(entry["root_success_authority"],
                                  loaded["ARCHIVE_RECEIPT.json"], normal)
    members = member_map(loaded["FILE_MANIFEST.json"])
    joined_membership(members, controls, ("ARCHIVE_RECEIPT.json", "FILE_MANIFEST.json"))
    for name in ("FAILURE.json", "OUTER_FAILURE.json", "FINALIZATION_FAILURE.json",
                 "science/FAILURE.json", "science/window/FAILURE.json",
                 "science/window/FINALIZATION_FAILURE.json"):
        need(name not in members and not (Path(root)/name).exists(), "No current producer failure: " + name)

    if saved:
        need(controls["public/OBSERVED_MANIFEST.json"] == upstream["saved_public_manifest"],
             "The already successful saved public manifest is immutable")
        process, outindex = loaded["PROCESS.json"], loaded["OUTPUT_INDEX.json"]
        successful_output(process, outindex)
        need(outindex.get("process") == controls["PROCESS.json"], "Saved process is indexed")
        after = loaded["SOURCE_AFTER.json"]
        need(after.get("same") is True and after.get("members") == upstream["saved_source_members"],
             "Every saved-producer source member matches its frozen closure")
        for name, record in upstream["saved_source_members"].items():
            need(members.get("source/"+name) == record, "Archived saved source identity")
        result = loaded["RESULT.json"]
        need(result.get("schema") == "natural400.saved-range-window-admission-result.v1"
             and result.get("complete") is True and result.get("original_source_status") == "FAILED"
             and result.get("original_qualification_relabelled") is False
             and result.get("new_encoder_model_training_calls") == 0,
             "Successful new saved-data admission preserves original failed operation")
        need(result.get("source") == entry["preparation_identity"], "Saved result source identity")
        need(loaded["ARCHIVE_RECEIPT.json"].get("all_SHA_CRC_EOF") is True
             and loaded["ARCHIVE_RECEIPT.json"].get("original_V2_failed_unchanged") is True,
             "Saved-admission complete original archive")
        manifest_name = "public/OBSERVED_MANIFEST.json"
        manifest = loaded[manifest_name]
        need(set(manifest) == SAVED_KEYS and manifest["schema"] == "natural400.saved-ranged-observation.v1",
             "Exact saved-observation manifest")
        source_and_public(manifest, entry, "natural400.saved-range-window-source.v2", SAVED_SOURCE_SHA)
        need(manifest["preparation_identity"]["source_commit"] == SAVED_COMMIT
             and manifest["new_saved_data_admission"] is True and manifest["original_operation_status"] == "FAILED",
             "Published saved-data source, without relabelling old failure")
        exported = result["exported"]["public_observations"]
        need(exported == {"name": manifest_name, **controls[manifest_name]}
             and result["exported"]["original_payload_bytes_unchanged"] is True,
             "Complete saved public return is bound to result")
        window_root, member_prefix = root, ""
    else:
        need(loaded["PROCESS.json"].get("exit_code") == 0
             and loaded["PROCESS.json"].get("timed_out") is False,
             "Actual remaining-window child exit zero")
        child = loaded["science/CHILD_RESULT.json"]
        need(child.get("passed") is True and child.get("complete_window_returned") is True
             and child.get("error") is None
             and all(child.get(k) == 0 for k in ("new_encoder_calls", "new_model_calls")),
             "Original child completed one window without model calls")
        after = loaded["science/SOURCE_AFTER.json"]
        need(after.get("same") is True and after.get("files") == upstream["remaining_source_members"],
             "Every remaining-producer source member matches the frozen closure")
        for name, record in upstream["remaining_source_members"].items():
            need(members.get("source/"+name) == record, "Archived remaining source identity")
        readback, outer = loaded["READBACK.json"], loaded["OUTER_RESULT.json"]
        need(outer.get("error") is None and outer.get("validation") == readback,
             "Complete independent original producer readback")
        need(readback.get("complete") is True and readback.get("fixed_selection_index") == index
             and readback.get("episode_id") == ORDER[index] and readback.get("containers") == 2
             and readback.get("codec_calls") == 8
             and all(readback.get(k) == 0 for k in ("new_HEADs", "new_selectors", "new_models"))
             and readback.get("source_full_MD5_unverified") is True,
             "One fixed original window, unchanged source-integrity scope")
        remaining_recovery_readback(index, readback)
        remaining_dns_readback(index, loaded["science/window/DNS_CLASSIFICATION.json"], child, readback)
        need(loaded["ARCHIVE_RECEIPT.json"].get("all_member_SHA_CRC_EOF") is True
             and loaded["ARCHIVE_RECEIPT.json"].get("private_originals_included") is True,
             "Root accepted original private archive separately")
        successful_output(loaded["science/window/PROCESS.json"], loaded["science/window/OUTPUT_INDEX.json"])
        need(loaded["science/window/OUTPUT_INDEX.json"].get("process") ==
             controls["science/window/PROCESS.json"], "Window process is indexed")
        manifest_name = "science/window/public/OBSERVED_MANIFEST.json"
        manifest = loaded[manifest_name]
        need(set(manifest) == REMAINING_KEYS
             and manifest["schema"] == "natural400.single-ranged-observation.v3",
             "Exact newly produced public observation")
        remaining_source_and_public(manifest, entry, upstream)
        need(manifest["original_window_and_codec_source_commit"] ==
             "2d8e6e5cf45015a10f863017a2c2326cb463ebae",
             "Original window and codec semantics remain byte-identical")
        window_root, member_prefix = root+"/science/window", "science/window/"

    provenance = manifest["preparation_identity"]
    need(members["PUBLICATION.original.json"]["sha256"] == provenance["publication_sha256"]
         and members["INPUT_BINDING.original.json"]["sha256"] == provenance["input_binding_sha256"],
         "Public provenance belongs to this archived successful producer")
    need(manifest["episode_id"] == ORDER[index] and manifest["source_selection_sha256"] == SELECTED_SHA
         and manifest["annotations_or_target_paths_in_manifest"] is False
         and type(manifest["new_foundation_forwards"]) is int and manifest["new_foundation_forwards"] == 0
         and type(manifest["private_target_commitment"]) is str
         and SHA.fullmatch(manifest["private_target_commitment"]) is not None,
         "Fixed public-only observation provenance")
    need(type(manifest["inputs"]) is list and len(manifest["inputs"]) == 4, "All four observed modalities")
    copied = []
    for mode, item in enumerate(manifest["inputs"]):
        need(type(item) is dict and set(item) == {"name", "bytes", "sha256"}
             and item["name"] == "public/observed/%d.raw" % mode,
             "Only canonical public observed files can be opened")
        original = {k: item[k] for k in ("bytes", "sha256")}
        need(members.get(member_prefix+item["name"]) == original, "Public payload is in original archive")
        name = "observed/%02d/%d.raw" % (index, mode)
        body = reader.relative(window_root, item["name"], original, name, cap=2*1024**2, payload=True)
        copied.append({"name": name, **identity(body)})
    return manifest, copied, {
        "ordinal": index, "episode_id": ORDER[index], "producer_kind": kind,
        "preparation_identity": provenance, "producer_root": root,
        "public_manifest": controls[manifest_name], "public_inputs": manifest["inputs"],
        "copied_inputs": copied, "normal": normal, "root_archive_authority": authority,
        "private_target_commitment": manifest["private_target_commitment"],
        "original_source_full_MD5_verified": False, "target_body_reads": 0}

def aggregate(config, source, reader, output):
    need(type(config) is list and len(config) == 16, "All sixteen actual successful producer bindings are required")
    selected_raw = source["SELECTED_METADATA.original.json"]
    need(identity(selected_raw)["sha256"] == SELECTED_SHA, "Frozen original selection bytes")
    selected = parse(selected_raw)
    need(selected.get("schema") == "natural400.fresh-selected-metadata.v2"
         and selected.get("automatic_substitution") is False
         and [r["episode_id"] for r in selected["selected"]] == list(ORDER), "No reselection or substitution")
    groups = [r["group_id"] for r in selected["selected"]]
    need(len(set(groups)) == 16, "Sixteen distinct originally selected participant groups")
    upstream = parse(source["UPSTREAM_PRODUCERS.json"])
    output.put("SELECTED_METADATA.original.json", selected_raw)
    rows, evidence = [], []
    remaining_publications = set()
    for index, (entry, metadata) in enumerate(zip(config, selected["selected"])):
        manifest, copied, proof = admit_one(index, entry, upstream, reader)
        need(metadata["group_id"] == "participant:"+metadata["participant_id"],
             "Original public participant/group mapping")
        rows.append({"ordinal": index, "episode_id": metadata["episode_id"],
                     "group_id": metadata["group_id"], "inputs": copied,
                     "private_target_commitment": manifest["private_target_commitment"]})
        proof["metadata_mapping"] = {k: metadata[k] for k in (
            "episode_id", "participant_id", "group_id", "public_split")}
        proof["metadata_mapping"]["source_selected_manifest_sha256"] = SELECTED_SHA
        evidence.append(proof)
        if index:
            p = manifest["preparation_identity"]
            remaining_publications.add((p["source_commit"], p["source_manifest_sha256"], p["publication_sha256"]))
    need(len(remaining_publications) == 1, "One fixed source publication for all remaining fifteen windows")
    provenance = {
        "schema": "natural400.ranged-public-cohort.v2",
        "selected_manifest_sha256": SELECTED_SHA, "rows": evidence,
        "complete_rows": 16, "complete_public_payloads": 64,
        "public_payload_bytes_copied_exactly": True, "target_body_reads": 0,
        "private_archive_read_by_encoder": False, "no_window_or_codec_replay": True,
        "old_prepare_profile_executed": False,
        "publisher_split_is_not_an_invented_experimental_split": True}
    proof_file = output.json("COHORT_SOURCE_MANIFEST.json", provenance)
    value = {
        "schema": "natural400.fresh-observed-media.v2", "selected_manifest_sha256": SELECTED_SHA,
        "rows": rows, "target_path_or_annotation_in_manifest": False,
        "preparation_identity": {
            "new_profile": "natural400.ranged-public-encoder.v3",
            "cohort_source_manifest_sha256": proof_file["sha256"],
            "format_compatibility_with_old_observations_reader_only": True,
            "old_full_GET_or_prepare_execution_claimed": False}}
    raw = canonical(value)
    result = output.put("OBSERVED_MANIFEST.json", raw)
    return raw, result, provenance
