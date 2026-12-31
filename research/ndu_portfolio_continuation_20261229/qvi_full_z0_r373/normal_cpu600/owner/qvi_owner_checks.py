"""Saved-record validation only; never calls a model or a numerical solver."""
import hashlib
import json
import struct

MIB = 1 << 20
IDS = ("dev_0000_a", "dev_1494_a", "dev_0000_b", "dev_1494_b",
       "teacher_input_0", "teacher_input_1")
TICKS = (80, 80, 80, 80, 16, 16)
COUNTS = {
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


def need(ok, message):
    if not ok:
        raise ValueError(message)


def word_records(raw, index, expected):
    n, mode = TICKS[index % 6], index // 6
    cuts = sorted(set((0, 1, 7, 8, 9, n // 2, n - 1, n)))
    specification = [(1, None), (10, 0), (11, n), (12, n), (13, None)]
    for j, cut in enumerate(cuts):
        specification.extend(((100 + 2 * j, cut), (101 + 2 * j, cut)))
    specification.extend(((200, n), (201, None)))
    pos, rows = 0, []
    for wanted_tag, cursor in specification:
        need(pos + 16 <= len(raw), "record header prefix")
        tag, count = struct.unpack_from("<QQ", raw, pos)
        pos += 16
        trace = (n if cursor is None else cursor) if mode else 0
        wanted = 429 + 448 * trace if cursor is None else 591 + 5 * n + 448 * trace
        need(tag == wanted_tag and count == wanted, "frozen record tag/shape")
        need(pos + 8 * count <= len(raw), "record full words present")
        if cursor is not None:
            header = struct.unpack_from("<10Q", raw, pos)
            need(header == (1, cursor, cursor, cursor, n, n - cursor,
                            int(cursor == n), 0, mode, n), "saved complete-state metadata")
        rows.append({"tag": tag, "words": count})
        pos += 8 * count
    need(pos == len(raw), "no missing/trailing record bytes")
    need(len(rows) == expected["records"] and len(raw) == expected["bytes"],
         "frozen per-group storage budget")
    return rows


def validate(output, stdout, read, static_budget):
    result_raw = read(output / "RESULT.json", 512 * 1024)
    result = json.loads(result_raw)
    final = json.loads(read(output / "FINAL.json", 512 * 1024))
    stream = json.loads(read(stdout, 65536))
    need(result["schema"] == "hepta.hcsn.qvi.full-z0.qualification.v1"
         and result["complete"] is True and result["all_passed"] is True
         and result["primary"] is None, "complete native result")
    counts = result["counts"]
    need(all(type(counts[k]) is int and counts[k] == v for k, v in COUNTS.items()),
         "exact frozen scientific counts")
    need(counts["reference_failed_partial_ticks_unknown"] is False
         and counts["cleanup_errors"] == [] and counts["secondary_errors"] == [],
         "native first/secondary/partial-error fields")
    need(final["schema"] == "hepta.hcsn.qvi.full-z0.final.v1"
         and final["accepted"] is True and final["result_written"] is True
         and final["primary"] is None and final["cleanup"] == [], "native final disk receipt")
    need(stream["schema"] == "hepta.hcsn.qvi.full-z0.stream-final.v1"
         and stream["accepted"] is True and stream["result_written"] is True
         and stream["final_written"] is True and stream["primary"] is None
         and stream["cleanup"] == [], "native later stream-final")
    need(len(result["groups"]) == 12, "twelve group results")
    groups, total_records, total_bytes = [], 0, 0
    for index, row in enumerate(result["groups"]):
        need(row == {"index": index, "case_id": IDS[index % 6], "mode": index // 6,
                     "ticks": TICKS[index % 6], "passed": True}, "complete fixed group row")
        name = "GROUP_%02d.words" % index
        raw = read(output / name, 4 * MIB)
        records = word_records(raw, index, static_budget["groups"][index])
        groups.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                       "records": records})
        total_records += len(records)
        total_bytes += len(raw)
    need((total_records, total_bytes) == (268, 16577568), "full raw record totals")
    return {"schema": "hepta.qvi.full-z0.owner-saved-validation.v1",
            "native_result": {"bytes": len(result_raw), "sha256": hashlib.sha256(result_raw).hexdigest()},
            "counts": counts, "logical_paths": 36, "original_ticks": 2112,
            "groups": groups, "records": total_records, "raw_bytes": total_bytes,
            "validation_scope": "exact counts and record shapes; no model or NDU replay",
            "backward_calls": 0, "training_steps": 0, "ndu_calls": 0}
