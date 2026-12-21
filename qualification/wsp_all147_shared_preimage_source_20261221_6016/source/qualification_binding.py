"""Read the complete retained21 synthetic qualification, never run it again."""
import hashlib
import io
import zipfile
from io_support import need, checked_file, parse_unique, pin_bytes

QUALIFICATION_KEY = "wsp601614-shared147-math-qualification-20261221-v1"
PROTOCOL_SHA = "d1542838a680ea9ebfdba4aa7d7b3109249c2e9f464fcf95e567b1be73588ad4"
RESULT_SHA = "bbd68ce416e814df61bca2b46b46f996a2c044d692faf8c8247ff27cdfb6c15b"
ARCHIVE_SHA = "527fed67a3a6dcdcf92176aa25ee99a5a1884f945869c781c0d58af00491c15a"
ROLES = ("qualification_protocol", "qualification_result", "qualification_process",
         "qualification_manifest", "qualification_archive", "qualification_request",
         "qualification_root_admission", "qualification_root_tool")
MATH_SOURCE_NAMES = ("planning_contracts.py", "f32_direct_projection.py", "software_backend.py",
                     "shared147_inverse.py", "exact_rounding.py", "exact_words.py")


def bind_retained_qualification(references, counters):
    need(set(ROLES) <= set(references), "complete actual21 reference closure")
    raw = {role: checked_file(references[role]) for role in ROLES}
    for role in ROLES:
        counters["qualification_reference_files_read"] += 1
        counters["qualification_reference_bytes_read"] += len(raw[role])
    need(references["qualification_protocol"]["sha256"] == PROTOCOL_SHA and
         references["qualification_result"]["sha256"] == RESULT_SHA and
         references["qualification_archive"]["sha256"] == ARCHIVE_SHA,
         "the single completed V3 qualification, not either source-only predecessor")
    # Fixed whole-byte pins are authoritative; field checks additionally make
    # the retained terminal and source closure explicit to the caller.
    protocol = parse_unique(raw["qualification_protocol"])
    result = parse_unique(raw["qualification_result"])
    process = parse_unique(raw["qualification_process"])
    manifest = parse_unique(raw["qualification_manifest"])
    need(protocol["key"] == QUALIFICATION_KEY and protocol["source_bytes"] == 104059,
         "actual V3 source aggregate and identity")
    need(result["key"] == QUALIFICATION_KEY and result["passed"] is True and
         result["status"] == "NEW_SYNTHETIC_MATH_QUALIFIED" and result["denials"] == [] and
         result["errors"] == [] and result["source_after"] is True and
         result["runtime_after"] is True and result["resources_after"] is True,
         "retained mathematical outcome and actual ending guards")
    need(process["key"] == QUALIFICATION_KEY and process["overall_passed"] is True and
         process["child_returncode"] == 0 and process["timeout"] is False and
         process["unknown_launch_outcome"] is False and process["errors"] == [] and
         process["source_after"] is True and process["runtime_after"] is True,
         "actual parent completion and no timeout or unknown launch")
    with zipfile.ZipFile(io.BytesIO(raw["qualification_archive"]), "r") as archive:
        infos = archive.infolist()
        need(len(infos) == 13 and len({item.filename for item in infos}) == 13 and
             sum(item.file_size for item in infos) == 48986,
             "all13 actual original members, no omitted failure or profile stream")
        members = {}
        for item in infos:
            name = item.filename
            need(not item.is_dir() and not name.startswith("/") and ".." not in name.split("/")
                 and 0 <= item.file_size <= 65536 and item.flag_bits & 1 == 0,
                 "bounded unencrypted fixed relative original member")
            value = archive.read(item)
            need(len(value) == item.file_size, "complete original ZIP member")
            members[name] = value
            counters["qualification_archive_members_read"] += 1
        expected = manifest["files"]
        need(type(expected) is list and len(expected) == 12 and
             len({row["path"] for row in expected}) == 12,
             "complete retained manifest without self entry")
        need(set(members) == {row["path"] for row in expected} | {"OUTPUT_MANIFEST.json"},
             "actual archive namespace exactly equals manifest plus its original bytes")
        for row in expected:
            need(pin_bytes(members[row["path"]]) == {"bytes": row["bytes"], "sha256": row["sha256"]},
                 "whole saved member identity")
        need(members["OUTPUT_MANIFEST.json"] == raw["qualification_manifest"] and
             members["work/RESULT.json"] == raw["qualification_result"] and
             members["control/PROCESS_RECEIPT.json"] == raw["qualification_process"],
             "retained result, parent receipt and manifest are exact archive members")
        claim = parse_unique(members["CLAIM.json"])
        launch = parse_unique(members["control/LAUNCH_INTENT.json"])
        need(claim["key"] == QUALIFICATION_KEY and claim["protocol_sha256"] == PROTOCOL_SHA
             and claim["one_parent_launch"] is True and claim["retries_permitted"] == 0 and
             launch["key"] == QUALIFICATION_KEY and launch["popen_attempts"] == 1 and
             launch["automatic_retry"] is False and launch["argv"][-1] == PROTOCOL_SHA,
             "actual durable claim and launch pin the single V3 request")
    return {"scientific_key": QUALIFICATION_KEY, "protocol_sha256": PROTOCOL_SHA,
        "result_sha256": RESULT_SHA, "archive_sha256": ARCHIVE_SHA,
        "actual_qualification_members_bound": 13,
        "new_math_source_qualification": "only the previously completed21 synthetic groups",
        "real_all147_compiler_or_full_admission_previously_executed": False,
        "old_groups_reexecuted": 0, "target_functions_called_by_this_reader": 0}
