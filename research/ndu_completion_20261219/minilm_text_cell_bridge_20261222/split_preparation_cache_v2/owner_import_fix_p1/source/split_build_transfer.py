"""Copy original completed build evidence and a retained ELF; never execute the ELF."""
from pathlib import Path
import os
from split_prepare_io import ROOT, need, pin, decode, encoded, relative, complete_H
from split_pack import Archive, CopySink, pack, output_directory

BUILD = ROOT / "build_run_v1"
ARTIFACT = "execution_artifacts/worker_host_lib_test"
PURE = (
    "minilm_text_sequence_v1::tests::minilm_q24_exact_ties_signed_zero_and_subnormal",
    "minilm_text_sequence_v1::tests::minilm_q24_nonfinite_range_and_noncanonical_words_reject",
    "minilm_text_sequence_v1::tests::minilm_packet_preserves_full384_shared_allocation_and_raw_identity",
    "minilm_text_sequence_v1::tests::minilm_packet_scope_epoch_request_and_runtime_cannot_be_rebound",
    "minilm_text_sequence_v1::tests::minilm_packet_last_word_mismatch_and_dimension_truncation_reject",
    "minilm_text_sequence_v1::tests::minilm_packet_token_masks_profile_and_unreturned_forward_reject",
    "minilm_text_sequence_v1::tests::minilm_packet_external_pin_and_extra_field_reject",
    "minilm_text_sequence_v1::tests::minilm_packet_raw_text_and_source_selection_are_independent_exact_inputs",
)


def destination_name(name):
    relative(name)
    return ("desktop_RESULT.json" if name == "RESULT.json" else
            "worker_host_lib_test" if name == ARTIFACT else
            "original/" + name)


def accepted_source(value):
    need(type(value) is dict and set(value) == {
        "H", "source_publication", "source_freeze", "result", "manifest", "artifact"},
        "fixed_accepted_source_build_fields")
    complete_H(value["H"])
    need(type(value["source_publication"]) is str and len(value["source_publication"]) == 40
         and value["source_publication"] != "0" * 40, "normal_source_publication")
    from split_prepare_io import valid_pin
    for key, cap in (("source_freeze", 65536), ("result", 16 << 20), ("manifest", 1 << 20)):
        valid_pin(value[key], cap)
    artifact = value["artifact"]
    need(set(artifact) == {"path", "pin", "metadata"}
         and artifact["path"] == str(BUILD / ARTIFACT), "fixed_original_retained_ELF_path")
    valid_pin(artifact["pin"], 512 << 20)


def join(value, result_raw, manifest_raw):
    need(pin(result_raw) == value["result"] and pin(manifest_raw) == value["manifest"],
         "exact_original_RESULT_and_manifest")
    result, manifest = decode(result_raw), decode(manifest_raw)
    need(result["schema"] == "hepta.minilm.qualification-result.v1"
         and result["stage"] == "build" and result["passed"] is True
         and result["first_error"] is None and result["cleanup_errors"] == []
         and result["source_freeze"] == value["source_freeze"]
         and [x["name"] for x in result["tests"]] == list(PURE)
         and len(result["commands"]) == 11
         and all(x["complete"] is True for x in result["commands"]),
         "original_eight_pure_and_eleven_closed_Owners")
    need(result["artifact"]["retained"] == value["artifact"]
         and manifest["RESULT.json"]["pin"] == value["result"]
         and manifest[ARTIFACT] == {
             "pin": value["artifact"]["pin"], "metadata": value["artifact"]["metadata"]},
         "whole_original_retained_artifact_join")
    need(type(manifest) is dict and 1 <= len(manifest) <= 257
         and sum(x["pin"]["bytes"] for x in manifest.values()) <= (1 << 30) + (16 << 20),
         "original_full_manifest_bound")
    for name, row in manifest.items():
        relative(name)
        need(set(row) == {"pin", "metadata"} and len(row["metadata"]) == 9,
             "original_file_metadata_schema")
        from split_prepare_io import valid_pin
        valid_pin(row["pin"], 512 << 20)
    return result, manifest


def export_build(io, cfg, record):
    need(cfg["host"] == "desktop", "desktop_build_export")
    value = cfg["accepted_build"]
    accepted_source(value)
    _, result_raw = io.read(BUILD / "RESULT.json", 16 << 20, keep=True)
    mf_row, manifest_raw = io.read(BUILD / "MANIFEST.json", 1 << 20, keep=True)
    result, manifest = join(value, result_raw, manifest_raw)
    specs, source_names = [], {}
    for name, old in sorted(manifest.items()):
        key = destination_name(name)
        specs.append({"path": key, "mode": "100755" if name == ARTIFACT else "100644",
                      "bytes": old["pin"]["bytes"], "sha256": old["pin"]["sha256"],
                      "git_blob": None})
        source_names[key] = (BUILD / name, old)
    specs.append({"path": "desktop_MANIFEST.json", "mode": "100644",
                  "bytes": len(manifest_raw), "sha256": pin(manifest_raw)["sha256"],
                  "git_blob": None})
    source_names["desktop_MANIFEST.json"] = (BUILD / "MANIFEST.json", mf_row)

    def read(spec):
        path, expected = source_names[spec["path"]]
        row, raw = io.read(path, 512 << 20, keep=True)
        need(row == expected, "full_original_manifest_member_stable:" + spec["path"])
        return row, raw

    output = output_directory("pack_build", cfg["host"])
    return pack(io, output, specs, read, record,
                {"kind": "accepted_desktop_build", "accepted_build": value})


def receive_build(io, cfg, record):
    need(cfg["host"] == "rog", "ROG_received_build_only")
    value = cfg["accepted_build"]
    accepted_source(value)
    accepted = cfg["accepted_pack"]
    complete_H(accepted["H"])
    archive = Archive(io, ROOT / "received_build_parts_v1/PACK.json", accepted["pin"],
                      (1 << 30) + (17 << 20), 258)
    need(archive.value["boundary"] == {
         "kind": "accepted_desktop_build", "accepted_build": value}, "same_accepted_build_export")
    provisional = {f["path"]: {"path": f["path"], "mode": f["mode"],
                    "bytes": f["pin"]["bytes"], "sha256": f["pin"]["sha256"], "git_blob": None}
                   for f in archive.files}
    archive.bind_specs(provisional)
    small = archive.scan(wants=("desktop_RESULT.json", "desktop_MANIFEST.json"))
    result, manifest = join(value, small["desktop_RESULT.json"], small["desktop_MANIFEST.json"])
    specs = {}
    for name, old in manifest.items():
        key = destination_name(name)
        specs[key] = {"path": key, "mode": "100755" if name == ARTIFACT else "100644",
                      "bytes": old["pin"]["bytes"], "sha256": old["pin"]["sha256"],
                      "git_blob": None}
        need(archive.by_path[key]["source"] == old,
             "original_same_host_metadata_preserved_as_evidence")
    specs["desktop_MANIFEST.json"] = {"path": "desktop_MANIFEST.json", "mode": "100644",
        "bytes": value["manifest"]["bytes"], "sha256": value["manifest"]["sha256"], "git_blob": None}
    archive.bind_specs(specs)
    destination = ROOT / "received_build_v1"
    need(not os.path.lexists(destination), "independent_create_only_ROG_receiving_directory")
    io.new_dir(destination)
    sink = CopySink(io, destination, specs)
    try:
        archive.scan(sink=sink)
    except BaseException as exc:
        sink.close_partial(exc)
        raise
    record["outputs"] = sink.outputs
    for name, before in sink.outputs.items():
        after, _ = io.read(destination / name, 512 << 20)
        need(after == before, "ROG_independent_full_destination_after:" + name)
    archive.final_inputs()
    parent = io.mkdirs(destination)
    try:
        os.fsync(parent)
    finally:
        io.close(parent)
    retained = sink.outputs["worker_host_lib_test"]
    need(retained["pin"] == value["artifact"]["pin"]
         and retained["metadata"][5] == 1 and retained["metadata"][2] & 0o7777 == 0o755,
         "same_ELF_bytes_independent_ROG_identity")
    observed = {
        "schema": "hepta.minilm.split-build-transfer.v1", "accepted_by_Root": False,
        "source_host": "desktop", "destination_host": "rog", "source_H": value["H"],
        "source_publication": value["source_publication"], "source_freeze": value["source_freeze"],
        "source_result": value["result"], "source_manifest": value["manifest"],
        "source_artifact": value["artifact"],
        "destination": {"path": str(destination / "worker_host_lib_test"), **retained},
        "transport_evidence": [accepted["pin"]] + [
            p["compressed_pin"] for p in archive.value["parts"]],
        "source_unchanged_at_transport": True, "destination_full_readback": True,
        "destination_directory_fsync": True, "complete": True, "first_error": None,
        "cleanup_errors": []}
    need(len(encoded(observed)) <= 65536, "small_Root_acceptance_receipt")
    row = io.put(destination / "TRANSFER_RECEIPT.observed.json", encoded(observed), 0o600)
    record["observed_transfer_receipt"] = {"pin": row["pin"], "metadata": row["metadata"]}
    record["source_full_manifest_members"] = len(manifest)
    record["actual_compiler_calls"] = record["actual_ELF_calls"] = record["actual_model_calls"] = 0
    record["Root_acceptance_required"] = True
    record["final_TRANSFER_RECEIPT_created"] = False
