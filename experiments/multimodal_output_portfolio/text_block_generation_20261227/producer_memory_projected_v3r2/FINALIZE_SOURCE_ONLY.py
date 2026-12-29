"""Package already saved source/static originals. Standard library only; no candidate import."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent
REMOTE = "/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v3"
JOB = "1a2b656f769-d253-3b387"
SF = "e9fd22fe2af606191f0cb5327479a088d47d8b3ce6125bdc0704e6782dc77059"
EF = "35302653c6662235db3ebdc2fc12f44552eb5039187a964bf18ac6d38b3d1a22"
PACKET = "7d5d65accf55f5e38fa6bd95c95d4023b663de5f92abd00011796bb1f5dd4b36"
ARCHIVE = "84c1e4b2f0429636fcdf2b322185164505653a12139439a8ffd14769ddbd3c88"


def raw(name):
    return (ROOT / name).read_bytes()


def parse(name):
    return json.loads(raw(name))


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def pin(name):
    return {"path": str(ROOT / name), **identity(raw(name))}


def put(name, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (ROOT / name).open("xb") as handle:
        handle.write(data)
    assert raw(name) == data
    return pin(name)


def main():
    packet = parse("SOURCE_PACKET.json")
    assert identity(raw("SOURCE_PACKET.json")) == {"bytes": 867112, "sha256": PACKET}
    assert identity(raw("source/SOURCE_MANIFEST.json")) == {"bytes": 9142, "sha256": SF}
    assert identity(raw("execution/EXECUTOR_MANIFEST.json")) == {"bytes": 925, "sha256": EF}
    sources = {}
    for prefix, key in (("source", "source_files"), ("execution", "executor_files")):
        for name, text in packet[key].items():
            relative = prefix + "/" + name
            assert raw(relative) == text.encode("utf-8")
            sources[relative] = identity(raw(relative))
    assert len(sources) == 69
    for prefix, name in (("source", "SOURCE_MANIFEST.json"), ("execution", "EXECUTOR_MANIFEST.json")):
        mf = parse(prefix + "/" + name)
        assert all(sources[prefix + "/" + n] == d for n, d in mf["files"].items())
    old_memory = ROOT.parent / "runtime_hia_text_block_producer_v3"
    memory_files = ["source/vendor/a72g_typed.py", "source/runner/tb2_artifacts.py",
                    "source/runner/run_text_block.py", "execution/tb2_success.py"]
    assert all(raw(n) == (old_memory / n).read_bytes() for n in memory_files)
    projection = ROOT.parent / "ndu_text_block_box_projection_v1" / "proposed"
    for name in ("tb2_training.py", "tb2_box_projection.py"):
        assert raw("source/research/" + name) == (projection / name).read_bytes()

    prefix = "normal_static/originals/"
    start = parse(prefix + "NORMAL_START.original.json")
    status = parse(prefix + "NORMAL_STATUS.original.json")
    logs = parse(prefix + "NORMAL_LOGS.original.json")
    assert start["job"]["id"] == status["job_id"] == logs["job_id"] == JOB
    assert start["reused"] is False
    assert start["job"]["idempotency_key"] == "ndu-text-block-v3r2-source-only-29c21622-20261226-v1"
    assert status["state"] == "succeeded" and status["exit_code"] == 0
    assert status["output_complete"] and status["output_durable"] and not status["timed_out"]
    for stream, size in (("stdout", 320), ("stderr", 0)):
        part = logs[stream]
        original = raw(prefix + stream + ".original")
        assert part["offset"] == 0 and part["next_offset"] == part["size"] == size and part["eof"]
        assert bytes.fromhex(part["bytes_hex"]) == part["text"].encode() == original
        assert len(original) == size
        assert status["log_bytes"][stream] == {"seen": size, "stored": size}
        assert status["log_synced"][stream] and not status["log_truncated"][stream]
        assert status["log_errors"][stream] is None
    report = parse(prefix + "STATIC_REPORT.json")
    after = parse(prefix + "SOURCE_AFTER.json")
    process = parse(prefix + "PROCESS.json")
    original_handoff = parse(prefix + "STATIC_HANDOFF.json")
    assert report["passed"] and report["AST_count"] == 54
    assert report["source_files"] == after["files"] == sources and after["unchanged"]
    assert all(report[k] == 0 for k in ("LP_calls", "native_calls", "candidate_imports", "scientific_calls", "target_body_reads"))
    assert process["error"] is None and not process["finalization_errors"]
    assert process["passed_before_archive"] and original_handoff["passed"]
    assert not original_handoff["finalization_errors"] and original_handoff["error"] is None
    assert parse(prefix + "ACTUAL_INVOCATION.json")["normal_job_id"] == JOB
    assert parse("normal_static/ARCHIVE_LOCAL_READBACK.json")["passed"]

    archive_name = "normal_static/preparation_v3.original.zip"
    assert identity(raw(archive_name)) == {"bytes": 514882, "sha256": ARCHIVE}
    expected = dict(parse(prefix + "ARCHIVE_MEMBERS.json"))
    expected["preparation_v3/ARCHIVE_MEMBERS.json"] = identity(raw(prefix + "ARCHIVE_MEMBERS.json"))
    assert len(expected) == 76
    with zipfile.ZipFile(ROOT / archive_name) as archive:
        infos = archive.infolist()
        assert len(infos) == len({i.filename for i in infos}) == 76
        assert {i.filename for i in infos} == set(expected)
        for info in infos:
            data = archive.read(info.filename)
            assert identity(data) == expected[info.filename]
            if info.filename in sources:
                assert data == raw(info.filename)
            elif info.filename == "SOURCE_PACKET.original.json":
                assert data == raw("SOURCE_PACKET.json")
            elif info.filename == "PREPARE_SOURCE.py":
                assert data == raw("metadata/PREPARE_SOURCE.py")
            elif info.filename.startswith("preparation_v3/"):
                assert data == raw(prefix + info.filename.split("/", 1)[1])
            else:
                raise AssertionError("Unmapped static archive original")
    controls = {n: pin(prefix + n) for n in (
        "NORMAL_START.original.json", "NORMAL_STATUS.original.json", "NORMAL_LOGS.original.json",
        "stdout.original", "stderr.original", "STATIC_HANDOFF.json", "STATIC_REPORT.json", "PROCESS.json",
        "SOURCE_AFTER.json", "ACTUAL_INVOCATION.json", "ARCHIVE_MEMBERS.json")}
    static_review = put("normal_static/CONTROL_REVIEW_FINAL.json", {
        "schema": "ndu.T.integrated-static-complete-review.v3r2", "passed": True,
        "normal_job": JOB, "normal_stream_bytes": [320, 0], "normal_reused": False,
        "AST_compile_only": 54, "all69_source_full_bytes_equal": True,
        "candidate_imports": 0, "scientific_calls": 0, "target_body_reads": 0,
        "archive": {**pin(archive_name), "members": 76, "all_members_full_SHA_CRC_EOF": True},
        "all_originals": controls, "supersedes_pending_archive_scope_only": "normal_static/CONTROL_REVIEW.json",
        "source_manifest": pin("source/SOURCE_MANIFEST.json"), "executor_manifest": pin("execution/EXECUTOR_MANIFEST.json"),
    })
    put("STATUS_FINAL.json", {
        "schema": "ndu.T.integrated-source.final-status.v3r2", "source_frozen": True,
        "phase": "source and actual source-only preparation complete; scientific execution not started",
        "supersedes_draft_status": "STATUS.json", "normal_static_job": JOB,
        "normal_static_passed": True, "pure5_actual_passed": True,
        "new_T_scientific_runs": 0, "current_preparation_new_target_reads": 0,
        "memory_only_V3_and_T2_FAILED_unchanged": True,
        "four_memory_python_files_identical": memory_files,
        "two_projection_python_files_identical": True,
    })
    reader_handoff = ROOT.parent / "ndu_text_block_projected_reader_patch_v1" / "HANDOFF.json"
    put("READER_OVERLAY_REFERENCE.json", {
        "schema": "ndu.T.projected-reader-overlay-reference.v1",
        "handoff": {"path": str(reader_handoff), **identity(reader_handoff.read_bytes())},
        "source_only_external_overlay": True, "reader_scientific_runs": 0,
        "not_part_of_producer_manifest": True,
        "old_raw_x_reconstruction_not_compatible": True,
        "future_profile_must_verify_raw_to_projected_full_words_and_all_original_margins": True,
    })

    excluded_names = {"DELIVERY_FILE_MANIFEST.json", "COMPLETE_SOURCE_STATIC_V3R2.zip", "READY_HANDOFF.json", "PUBLICATION_INDEX.json"}
    members = {}
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(ROOT).as_posix()
        if name in excluded_names or name.startswith("normal_static/transfer/") or "__pycache__" in path.parts:
            continue
        assert not path.is_symlink()
        members[name] = identity(path.read_bytes())
    manifest = put("DELIVERY_FILE_MANIFEST.json", {
        "schema": "ndu.T.integrated-source-delivery-manifest.v3r2", "files": members,
        "transport_chunks_excluded_from_archive": True,
        "all_source_and_exact_request_and_normal_control_originals_included": True,
    })
    all_members = dict(members)
    all_members["DELIVERY_FILE_MANIFEST.json"] = identity(raw("DELIVERY_FILE_MANIFEST.json"))
    bundle_name = "COMPLETE_SOURCE_STATIC_V3R2.zip"
    with zipfile.ZipFile(ROOT / bundle_name, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(all_members):
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100600 << 16
            archive.writestr(entry, raw(name))
    with zipfile.ZipFile(ROOT / bundle_name) as archive:
        assert set(archive.namelist()) == set(all_members)
        assert len(archive.namelist()) == len(all_members)
        for name, descriptor in all_members.items():
            value = archive.read(name)
            assert identity(value) == descriptor and value == raw(name)
    ready = {
        "schema": "ndu.T.integrated-source-ready-handoff.v3r2", "ready_for_root_publication": True,
        "scientific_execution_started": False, "local_root": str(ROOT), "host": "rog", "owned_root": REMOTE,
        "SOURCE_PACKET": pin("SOURCE_PACKET.json"), "source_manifest": pin("source/SOURCE_MANIFEST.json"),
        "executor_manifest": pin("execution/EXECUTOR_MANIFEST.json"),
        "source_members_including_manifests": 69, "science_payloads": 61, "executor_payloads": 6,
        "source_and_executor_original_schema_retained_for_ABI": "v2; revision and source identities define independent V3r2 candidate",
        "static": {"job_id": JOB, "key": start["job"]["idempotency_key"], "normal_state": "succeeded", "exit_code": 0,
                   "normal_output_complete": True, "normal_output_durable": True, "stream_bytes": [320, 0], "AST": 54,
                   "request": pin("metadata/NORMAL_STATIC_REQUEST.json"), "controls": controls,
                   "complete_review": static_review, "archive": {**pin(archive_name), "members": 76,
                   "remote_path": REMOTE + "/preparation_v3.original.zip", "all_members_full_SHA_CRC_EOF": True}},
        "minimal_changes": {"four_memory_modules_exact": memory_files, "projection_modules_exact": [
            "source/research/tb2_training.py", "source/research/tb2_box_projection.py"],
            "diff_from_frozen_memory_V3": pin("INTEGRATION_FROM_MEMORY_V3.patch"),
            "diff_from_original_FAILED_T2": pin("FULL_FROM_ORIGINAL_T_V2.patch"), "all_file_relations": pin("FILE_RELATIONS.json")},
        "count_and_resource_contract": parse("COUNT_AND_MEMORY_CONTRACT.json"),
        "pure5_actual_handoff": pin("provenance/PURE5_ACTUAL_HANDOFF.json"),
        "pure5_scope": "Five small synthetic memory cases passed; this does not prove complete T fits 2GiB or 180s.",
        "projection_proof_handoff": pin("provenance/PROJECTION_HANDOFF.json"),
        "new_actual_LP_hard_generation_score_and_native_primal_still_required": True,
        "historical_operator_staging": "Reuse original T2 preparation evidence; new source preparation reads zero target bodies.",
        "cohort_binding_proposed": pin("metadata/ROOT_COHORT_INPUT_BINDING.proposed.json"),
        "publication_template": pin("metadata/ROOT_ACTUAL_PUBLICATION.template.json"),
        "normal_scientific_request_template": pin("metadata/NORMAL_START.template.json"),
        "scientific_key": "ndu-text-block-first-real-29c21622-20261226-v3",
        "only_after_root_publication": ["Fill actual commit and tree", "Create/read back actual publication and cohort binding", "Fill their exact SHA in normal request", "Root starts once; no automatic retry"],
        "new_admission_is_required_for_independent_projected_reader": pin("READER_OVERLAY_REFERENCE.json"),
        "old_T2_FAILED_and_memory_only_V3_preserved": True,
        "delivery_manifest": manifest,
        "complete_bundle": {**pin(bundle_name), "members": len(all_members), "all_members_full_SHA_CRC_EOF": True},
        "new_science_runs_here": 0,
    }
    ready_pin = put("READY_HANDOFF.json", ready)
    publish = dict(all_members)
    publish["READY_HANDOFF.json"] = identity(raw("READY_HANDOFF.json"))
    publish[bundle_name] = identity(raw(bundle_name))
    put("PUBLICATION_INDEX.json", {"schema": "ndu.T.integrated-publication-index.v3r2", "root": str(ROOT), "files": publish,
                                   "scientific_source_immutable": True, "no_git_ref_changed": True})
    print(json.dumps({"passed": True, "ready": ready_pin, "complete_bundle": ready["complete_bundle"],
                      "static_job": JOB, "source_members": 69, "AST": 54, "scientific_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
