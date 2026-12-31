"""Join saved source/input/control receipts; no science modules are imported."""
import stat

EXPECTED_COUNTS = {
    "checks": 438, "word_comparisons": 1389776,
    "reference_attempts": 12, "reference_successes": 12,
    "reference_successful_ticks": 704, "typed_begin_attempts": 24,
    "typed_begin_successes": 24, "typed_step_attempts": 1408,
    "typed_successful_ticks": 1408, "typed_finish_attempts": 24,
    "typed_finish_successes": 24, "checkpoint_attempts": 104,
    "resume_attempts": 104, "rejected_begin_attempts": 5,
    "rejected_begin_successes": 5, "persisted_record_attempts": 268,
    "persisted_records": 268, "persisted_bytes": 16577568,
}
IDS = ("dev_0000_a", "dev_1494_a", "dev_0000_b", "dev_1494_b",
       "teacher_input_0", "teacher_input_1")
TICKS = (80, 80, 80, 80, 16, 16)


def audit_receipts(artifacts, members, private, binding, api, checks):
    pin, decode, need = api["pin"], api["decode"], api["need"]

    def check(label, yes):
        checks.append({"name": label, "ok": bool(yes)})
        need(yes, label)

    def errors_empty(value):
        return value == {"primary": None, "later": [], "cleanup": []}

    def snapshot(label, value, wanted):
        check(label + ": exact names", set(value) == set(wanted))
        for name, expected in wanted.items():
            row = value[name]
            check(label + ": content:" + name, row["content"] == expected)
            meta = row["path_metadata"]
            check(label + ": metadata:" + name, type(meta) is list and len(meta) == 9
                  and all(type(v) is int for v in meta) and stat.S_ISREG(meta[2])
                  and meta[6] == expected["bytes"]
                  and row["same_fd_before_after_checked"] is True)

    owner = decode(artifacts["QVI_Z0_OWNER.json"])
    check("owner schema/status", owner["schema"] == "hepta.qvi.full-z0.cpu600-owner.v1"
          and owner["status"] == "PASS" and errors_empty(owner["errors"])
          and errors_empty(owner["errors_before_archive"]))
    check("owner boundaries", owner["all_word_bytes_private"] is True
          and owner["native_calls_replayed"] is False
          and owner["aggregate_quota_proved"] is False
          and owner["process_group_quiescence_proved"] is False
          and owner["provider_status"] == "requires_external_normal_owner_receipt"
          and owner["final_stdout_status"] == "requires_external_capture_with_exit0")
    check("owner deadlines", owner["science_deadline_seconds"] == 480
          and owner["collection_deadline_seconds"] == 550)
    child = owner["child"]
    check("one child terminal", child["spawn_attempted"] is True and child["pid"] > 0
          and child["launch_outcome_unknown"] is False and child["returncode"] == 0
          and child["reaped"] is True)
    check("both child streams EOF", set(child["streams"]) == {"stdout", "stderr"}
          and all(row["eof"] is True and row["overflow_byte_retained"] is False
                  for row in child["streams"].values()))
    for stream in ("stdout", "stderr"):
        raw = artifacts["QVI_Z0." + stream]
        check("exact child stream byte count:" + stream,
              type(child["streams"][stream]["bytes"]) is int
              and child["streams"][stream]["bytes"] == len(raw)
              and len(raw) <= 65536 and members["streams/QVI_Z0." + stream] == raw)
    check("native stderr empty", artifacts["QVI_Z0.stderr"] == b"")
    check("source owner before/after", owner["wrapper_before"] == owner["wrapper_after"] == binding["wrapper"]
          and pin(members["control/OWNER_SOURCE.original.py"]) == binding["wrapper"])
    wanted_sources = {row["name"]: {"bytes": row["bytes"], "sha256": row["sha256"]}
                      for row in binding["sources"]}
    for name, wanted in wanted_sources.items():
        check("public exact source:" + name, pin(members["source/" + name]) == wanted)
    check("public parent full bytes", pin(members["control/PARENT_BUNDLE.original.json"]) == binding["parent"])
    check("public embedded pack full bytes", pin(members["control/PUBLIC_PACK.original.json"]) == binding["public_pack"])
    snapshot("source before", owner["source_before"], wanted_sources)
    snapshot("source after", owner["source_after"], wanted_sources)
    check("32 source before/after equality", owner["source_before"] == owner["source_after"])
    snapshot("input before", owner["input_before"], binding["input_members"])
    snapshot("input after", owner["input_after"], binding["input_members"])
    check("4 input before/after equality", owner["input_before"] == owner["input_after"])
    for name, wanted in binding["input_members"].items():
        check("private whole member:" + name, pin(private[name]) == wanted)
    check("container before/after", owner["private_container_before"]
          == owner["private_container_after"] == binding["input_container"]
          == pin(members["private/" + binding["input_name"]]))
    before, after = (decode(members["control/" + label + ".json"]) for label in ("BEFORE", "AFTER"))
    check("separate source/input before file", before == {"sources": owner["source_before"],
          "inputs": owner["input_before"], "container": binding["input_container"]})
    check("separate source/input after file", after == {"sources": owner["source_after"],
          "inputs": owner["input_after"], "container": binding["input_container"]})
    resources = decode(members["control/CHILD_RESOURCES.json"])
    check("resource schema/phase", resources["schema"] == "hepta.qvi.full-z0.child-resources.v1"
          and resources["phase"] == "before_exec")
    check("child identity", resources["pid"] == resources["pgid"] == resources["sid"] == child["pid"]
          and resources["isolated"] == resources["no_site"] == 1
          and resources["dont_write_bytecode"] is True)
    for label, bound in (("cpu", (550, 560)), ("as", (16 << 30, 16 << 30)),
                         ("fsize", (4 << 20, 4 << 20))):
        for origin, actual in (("parent", owner["parent_limits"][label]),
                               ("child", resources["limits"][label])):
            check(origin + " inherited " + label, type(actual) is list and len(actual) == 2
                  and all(type(v) is int and 0 < v <= cap for v, cap in zip(actual, bound)))
    check("largest group fits inherited limit", resources["limits"]["fsize"][0] >= 3495176)
    check("single CPU / nice / no raised limit", len(resources["affinity"]) == 1
          and type(resources["affinity"][0]) is int and resources["nice_after"] >= 15
          and resources["raise_inherited_limits"] is False
          and resources["aggregate_quota_proved"] is False)
    argv = owner["child_argv"]
    check("exact child control form", len(argv) == 11 and argv[1:4] == ["-I", "-S", "-B"]
          and argv[4].endswith("/source/owner/QVI_CHILD_CONTROL.py")
          and argv[5].endswith("/private/qvi_full_z0_qualify")
          and argv[6].endswith("/private/inputs/BASE_AFTER.hcsnq")
          and argv[7].endswith("/private/inputs/FIXED_INPUTS.bin")
          and argv[8].endswith("/result") and argv[9].endswith("/control")
          and resources["argv"] == argv[5:9]
          and resources["science_deadline_ns"] == int(argv[10]))
    check("complete build original join", private["BUILD_RECEIPT.json"]
          == artifacts["QVI_Z0_BUILD.json"] == members["control/BUILD_RECEIPT.original.json"])
    result = decode(members["native/RESULT.json"])
    final = decode(members["native/FINAL.json"])
    stream = decode(artifacts["QVI_Z0.stdout"])
    check("native complete result", result["schema"] == "hepta.hcsn.qvi.full-z0.qualification.v1"
          and result["complete"] is True and result["all_passed"] is True and result["primary"] is None)
    counts = result["counts"]
    for name, expected in EXPECTED_COUNTS.items():
        check("reported native counter:" + name, type(counts[name]) is int and counts[name] == expected)
    check("native error counters", counts["reference_failed_partial_ticks_unknown"] is False
          and counts["cleanup_errors"] == [] and counts["secondary_errors"] == [])
    check("native final disk", final == {"schema": "hepta.hcsn.qvi.full-z0.final.v1",
          "accepted": True, "result_written": True, "primary": None, "cleanup": []})
    check("native later stream final", stream == {"schema": "hepta.hcsn.qvi.full-z0.stream-final.v1",
          "accepted": True, "result_written": True, "final_written": True, "primary": None, "cleanup": []})
    check("complete group rows", len(result["groups"]) == 12)
    for index, row in enumerate(result["groups"]):
        check("group row:%d" % index, row == {"index": index, "case_id": IDS[index % 6],
              "mode": index // 6, "ticks": TICKS[index % 6], "passed": True})
    validation = decode(members["control/OUTPUT_VALIDATION.json"])
    check("disk/output validation same", validation == owner["saved_validation"])
    check("validation counters", validation["counts"] == counts
          and validation["native_result"] == pin(members["native/RESULT.json"])
          and validation["logical_paths"] == 36 and validation["original_ticks"] == 2112
          and validation["records"] == 268 and validation["raw_bytes"] == 16577568
          and validation["backward_calls"] == validation["training_steps"] == validation["ndu_calls"] == 0)
    check("twelve validation descriptors", len(validation["groups"]) == 12)
    for index, group in enumerate(validation["groups"]):
        name = "GROUP_%02d.words" % index
        check("raw group descriptor:" + name, group["name"] == name
              and {"bytes": group["bytes"], "sha256": group["sha256"]} == pin(members["native/" + name]))
    earlier = decode(members["control/OWNER_BEFORE_ARCHIVE.json"])
    check("earlier owner is not a final success claim", earlier["status"] == "FAIL"
          and errors_empty(earlier["errors_before_archive"]))
    for name in ("child", "source_before", "source_after", "input_before", "input_after",
                 "private_container_before", "private_container_after", "saved_validation"):
        check("prearchive/final owner unchanged:" + name, earlier[name] == owner[name])
    archive = owner["archive"]
    check("archive complete", archive["schema"] == "hepta.qvi.full-z0.private-archive.v1"
          and archive["complete"] is True and archive["compression"] == "ZIP_STORED"
          and archive["all_word_bytes_private"] is True and owner["missing_archive_members"] == [])
    check("exact original artifact keys", set(owner["artifacts"]) == set(binding["artifacts"]) - {"QVI_Z0_OWNER.json"})
    for name, wanted in owner["artifacts"].items():
        check("outer artifact original:" + name, wanted == pin(artifacts[name]))
    check("seven slot receipts", len(archive["slots"]) == 7)
    for index, slot in enumerate(archive["slots"]):
        name = binding["artifacts"][index]
        check("slot receipt:" + name, slot["name"] == name
              and slot["expected"] == slot["observed"] == slot["actual_after_write"] == pin(artifacts[name]))
    check("actual bounded native bytes", owner["native_file_bytes_observed"]
          == sum(len(raw) for name, raw in members.items() if name.startswith("native/"))
          <= 25 * (1 << 20))
    check("child resources exact byte accounting", owner["child_control_file_bytes_observed"]
          == len(members["control/CHILD_RESOURCES.json"]) <= 2 * 65536)
    check("physical before receipt accounting", owner["physical_bytes_before_receipt"]
          == owner["parent_written_bytes_before_receipt"] + owner["native_file_bytes_observed"]
          + owner["child_control_file_bytes_observed"] <= 64 * (1 << 20))
    return {"reported_counts": counts, "logical_paths": 36, "ticks": 2112,
            "source_members": 32, "input_members": 4, "native_result_pin": pin(members["native/RESULT.json"]),
            "owner_pin": pin(artifacts["QVI_Z0_OWNER.json"]), "resource_receipt": resources,
            "provider_status": "pinned external receipts require separate root interpretation",
            "late_owner_stdout_status": "not inferred from this earlier disk owner receipt",
            "model_execution_by_auditor": False, "native_build_reexecuted": False}
