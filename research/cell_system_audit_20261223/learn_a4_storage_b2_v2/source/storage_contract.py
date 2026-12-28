"""Explicit B2 aggregate-retention extension; no model work or run authority."""
import pathlib
from bindings import require, pin, pinned, decode, PROTOCOL
from capacity_admission import checked_root_admission

LIMIT_BYTES = 512 * 1024 * 1024
OLD_LIMIT_BYTES = 128 * 1024 * 1024
OLD_SOURCE = "460ca447d95612183d20856a9cc3cdbf535243f692a26c6ceb354ac149b6925d"
OLD_BINARY = "f447a5078ee05e42913efdf10d8a500a5528b035a84e3c5ab8953106eb34bf3e"
OLD_QUALIFICATION = "660c74f40c422d3d75dcbe6a9eab03925880da22fdcbb72e919e3e3f8a58f6ad"
OLD_FAILURE = "9550d9b4a7289bfa37875ca5a2692ca3b7bc1e59d0459d22d999bf1dbb1f9aea"


def admit(config, source_root):
    original = pin(pathlib.Path(source_root) / "protocol/STORAGE_B2.json", 65536)
    require(config["storage_contract"] == original, "exact separately reviewed B2 capacity extension")
    value = decode(pinned(original, 65536))
    require(value["schema"] == "hepta.learn.har.a4-storage-contract.b2"
            and value["base_scientific_protocol_sha256"] == PROTOCOL
            and value["overrides"] == [{"path": "resource_design_ceiling.output_bytes",
                                       "from": OLD_LIMIT_BYTES, "to": LIMIT_BYTES}]
            and value["unit_count"] == 56
            and value["uniform_for_all_arms_and_seeds"] is True
            and value["unit_active_limit_ns"] == 1_200_000_000_000
            and value["memory_limit_bytes"] == 2 * 1024**3
            and value["A2_directory_entry_limit"] == 131072
            and value["online_compression_or_original_deletion"] is False
            and value["B1_resume_or_success_reclassification"] is False,
            "only declared uniform aggregate capacity changes")
    failure = config["prior_study_failure"]
    require(failure["sha256"] == OLD_FAILURE, "original B1 failed controller remains in lineage")
    pinned(failure, 65536)
    return value


def portable_parent(config, qualification):
    original = qualification["parent_qualification"]
    local = config["a2_parent_qualification"]
    require(original["sha256"] == OLD_QUALIFICATION
            and pathlib.PurePosixPath(original["path"]).is_absolute()
            and local["bytes"] == original["bytes"] and local["sha256"] == original["sha256"],
            "explicit same-byte local parent copy; preserve the original producer path")
    return decode(pinned(local, 1048576))


def qualified_a2(config):
    q = decode(pinned(config["a2_qualification"], 1048576))
    require(q["schema"] == "hepta.research.har.a2-capacity-wrapper.b2"
            and q["status"] == "PASS"
            and q["source_manifest_sha256"] == config["a2_source_manifest"]["sha256"]
            and q["binary_sha256"] == config["a2_binary"]["sha256"]
            and q["original_child"]["returncode"] == 0
            and q["original_terminal_deadline_gate"]["status"] == "PASS",
            "new actual B2 source/binary and its own finite qualification")
    parent = portable_parent(config, q)
    require(parent["status"] == "PASS" and parent["original_child"]["returncode"] == 0
            and parent["original_result"]["confirmed_reader_calls_from_original_checked_artifacts"] == 133
            and parent["original_result"]["phase_checks_completed"] == 30
            and parent["source_manifest_sha256"] == OLD_SOURCE
            and parent["binary_sha256"] == OLD_BINARY
            and parent["original_terminal_deadline_gate"]["status"] == "PASS",
            "the old 30/133 remains a parent result, never renamed as a new execution")
    lineage = q["source_lineage"]
    require(lineage["status"] == "PASS"
            and lineage["parent_source_manifest_sha256"] == OLD_SOURCE
            and lineage["parent_binary_sha256"] == OLD_BINARY
            and lineage["candidate_source_manifest_sha256"] == config["a2_source_manifest"]["sha256"]
            and lineage["candidate_binary_sha256"] == config["a2_binary"]["sha256"]
            and lineage["changed_rust_paths"] == [
                "source/codex-rs/hepta-agentd/examples/learn_r1_a2/contract.rs"]
            and lineage["unchanged_rust_files"] == 17
            and lineage["unchanged_product_reference_files"] == 58
            and lineage["literal_replacement"] == {
                "from": "pub const MAX_OUTPUT: u64 = 128 * 1024 * 1024;",
                "to": "pub const MAX_OUTPUT: u64 = 512 * 1024 * 1024;"},
            "full source delta is the declared capacity constant only")
    result = q["original_result"]
    require(result["status"] == "PASS" and result["actual_a2_child_attempts"] == 6
            and result["actual_successful_invocations"] == 2
            and result["actual_expected_refusals"] == 4
            and result["actual_reader_calls"] == 17
            and result["actual_native_calls"] == 0
            and result["unknown_reader_upper"] == 0
            and result["original_v9_qualification_reexecuted"] is False
            and result["official_data_rows"] == 0
            and result["python_capacity_status"] == "PASS",
            "fixed new capacity roster, actual retained results and no hidden retry")
    checked_root_admission(config, q)
    return q
