"""One bounded reanalysis of public CSV records; no checkpoint or editor replay."""
from pathlib import Path
from collections import Counter
import csv
import hashlib
import io
import json
import os
import resource
import signal
import time

ROOT = Path(__file__).resolve().parent


def fingerprint(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.alarm(8)
    wall, cpu = time.monotonic(), time.process_time()
    protocol = json.loads((ROOT / "AUDIT_PROTOCOL_V2_FROZEN.json").read_bytes())
    assert fingerprint(Path(__file__).read_bytes()) == protocol["audit_source"]
    raw = {}
    for row in protocol["inputs"]:
        data = (ROOT / "source" / row["path"]).read_bytes()
        assert fingerprint(data) == {k: row[k] for k in ("bytes", "sha256")}
        raw[row["path"]] = data
    output = ROOT / "records_actual_v2"
    output.mkdir(mode=0o700)
    sessions = list(csv.DictReader(io.StringIO(raw["submission_analysis/inventory.csv"].decode())))
    parameters = list(csv.DictReader(io.StringIO(raw["submission_analysis/candidate_parameters.csv"].decode())))
    by_id = {row["session_id"]: row for row in sessions}
    assert len(by_id) == len(sessions)
    for row in sessions:
        for field in ("accepted_on_validation", "accepted_and_positive_test_gain_and_retention"):
            assert row[field] in (("True", "False") if field == "accepted_on_validation" else ("True", "False", ""))
        assert row["accepted_and_positive_test_gain_and_retention"] != "True" or row["accepted_on_validation"] == "True"
    for row in parameters:
        assert row["session_id"] in by_id
        assert row["source_sha256"] == by_id[row["session_id"]]["source_sha256"]
    changed = [row for row in parameters if row["stage"] == "evaluated" and row["category"] != "no change"]
    accepted_final = [row for row in parameters if row["stage"] == "final" and row["terminal_status"] == "valid_repair"]
    counts = {
        "sessions": len(sessions),
        "accepted": sum(row["accepted_on_validation"] == "True" for row in sessions),
        "heldout_as_labeled_by_authors": sum(row["accepted_and_positive_test_gain_and_retention"] == "True" for row in sessions),
        "evaluated_changes": len(changed),
        "output_only_evaluated_changes": sum(row["category"].startswith("output") for row in changed),
        "output_only_accepted": sum(row["category"].startswith("output") for row in accepted_final),
    }
    assert list(counts.values()) == [629, 147, 133, 581, 571, 146]
    groups = {}
    for field in ("editor", "dataset", "architecture", "editable_parameters", "study"):
        groups[field] = {}
        for row in sessions:
            cell = groups[field].setdefault(row[field], {"sessions": 0, "accepted": 0, "heldout_as_labeled_by_authors": 0})
            cell["sessions"] += 1
            cell["accepted"] += int(row["accepted_on_validation"] == "True")
            cell["heldout_as_labeled_by_authors"] += int(row["accepted_and_positive_test_gain_and_retention"] == "True")
    unchanged = all((ROOT / "source" / path).read_bytes() == data for path, data in raw.items())
    assert unchanged
    result = {
        "schema": "diagnosis-public-records-after-only-reanalysis-v88",
        "upstream_commit": protocol["upstream_commit"],
        "completed": True,
        "counts": counts,
        "parameter_table_rows": len(parameters),
        "outcome_label_counts": {field: dict(Counter(row[field] for row in sessions)) for field in ("accepted_on_validation", "accepted_and_positive_test_gain_and_retention")},
        "missing_test_outcome_statuses": dict(Counter(row["status"] for row in sessions if row["accepted_and_positive_test_gain_and_retention"] == "")),
        "accepted_final_rows": len(accepted_final),
        "accepted_categories": dict(sorted(Counter(row["category"] for row in accepted_final).items())),
        "grouped_sessions": groups,
        "all_parameter_rows_joined_to_original_source_identity": True,
        "inputs_unchanged": unchanged,
        "actual_CPU_seconds": time.process_time() - cpu,
        "actual_wall_seconds": time.monotonic() - wall,
        "checkpoint_files_loaded_or_hashed": 0,
        "target_forward_backward_editor_calls": 0,
        "scope": "Recomputed counts and joins from pinned published CSVs only; author outcome labels, not new held-out inference or full author reproduce.py execution.",
    }
    data = (json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
    with (output / "RESULT.json").open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"counts": counts, "result": fingerprint(data), "completed": True}))


if __name__ == "__main__":
    main()
