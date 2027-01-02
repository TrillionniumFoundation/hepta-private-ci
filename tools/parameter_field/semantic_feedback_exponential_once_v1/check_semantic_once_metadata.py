"""Identity, trace and saved-value checks only; never imports scientific modules."""
import argparse
import base64
from fractions import Fraction
import hashlib
import json
from pathlib import Path

MAX_TOTAL = 100663296
MAX_FILE = 134217728
EXPECTED = {
    "profile.field_row": (12, 3, 9),
    "profile.parent_statistics": (10, 7, 3),
    "profile.retention_bound": (1, 1, 0),
    "profile.verify_candidate": (8, 8, 0),
    "storage.write_field_bytes": (4, 2, 2),
    "storage.read_field_bytes": (11, 2, 9),
    "reference.exp_negative_bounds": (32, 30, 2),
}
TESTS = [
    "test_01_exact_semantic_feedback", "test_02_time_and_shared_gradient",
    "test_03_accepted_saved_candidate", "test_04_merit_and_retention_rejections",
    "test_05_zero_weight_noop", "test_06_profile_and_budget_refusals",
    "test_07_strict_storage_roundtrip_and_refusals",
]


class MetadataMismatch(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise MetadataMismatch(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, limit=MAX_FILE):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit+1)
    need(len(raw) <= limit, "metadata file byte budget")
    return raw


def mapping(node):
    need(type(node) is dict and set(node) == {"$dict"}, "lossless mapping tag")
    items = node["$dict"]
    need(type(items) is list and all(type(x) is list and len(x) == 2
        and type(x[0]) is str for x in items), "lossless mapping entries")
    result = dict(items)
    need(len(result) == len(items), "lossless mapping duplicate key")
    return result


def sequence(node):
    need(type(node) is dict and len(node) == 1
         and next(iter(node)) in ("$tuple", "$list"), "lossless sequence tag")
    return next(iter(node.values()))


def raw_bytes(node):
    need(type(node) is dict and set(node) == {"$bytes_base64", "bytes", "sha256"}, "bytes capture tag")
    raw = base64.b64decode(node["$bytes_base64"], validate=True)
    need(len(raw) == node["bytes"] and digest(raw) == node["sha256"], "bytes capture identity")
    return raw


def integer(node):
    need(type(node) is dict and set(node) == {"$int"}
         and type(node["$int"]) is str and len(node["$int"]) <= 2468, "integer capture tag")
    value = int(node["$int"])
    need(str(value) == node["$int"], "integer capture normalization")
    return value


def fields(node):
    need(type(node) is dict and "$dataclass" in node and "fields" in node, "dataclass capture tag")
    result = dict(node["fields"])
    need(len(result) == len(node["fields"]), "dataclass field names")
    return result


def budget_values(node):
    if node is None or type(node) is not dict:
        return None
    if "$dataclass" in node and node["$dataclass"].endswith(".Budget"):
        values = fields(node)
        category = values["categories"]
    elif "$object" in node and node["$object"].endswith(".StorageBudget"):
        values = mapping(node["attributes"])
        category = values["counts"]
    else:
        return None
    categories = {key: integer(value) for key, value in mapping(category).items()}
    used, limit = integer(values["used"]), integer(values["limit"])
    need(used >= 0 and limit > 0 and sum(categories.values()) == used
         and all(value >= 0 for value in categories.values()), "captured budget arithmetic")
    return {"used": used, "limit": limit, "categories": categories}


def compare_saved_field(document, node):
    need(node["$dataclass"].endswith(".Field"), "saved value is a Field")
    actual = fields(node)
    need(set(actual) == {"H", "beta", "B", "T", "sigma", "nu", "delta", "p"}, "saved Field schema")
    for name in ("T", "sigma", "nu", "delta"):
        need(actual[name] == {"$fraction": document[name]}, "saved scalar differs: "+name)
    need(integer(actual["p"]) == document["p"], "saved p differs")
    for row, saved in zip(sequence(actual["H"]), document["H"]):
        need(sequence(row) == [{"$fraction": x} for x in saved], "saved H differs")
    need(sequence(actual["beta"]) == [{"$fraction": x} for x in document["beta"]], "saved beta differs")
    rows = sequence(actual["B"])
    need(len(rows) == len(document["B"]) and len(sequence(actual["H"])) == len(document["H"]),
         "saved matrix shape differs")
    for row, saved in zip(rows, document["B"]):
        need(sequence(row) == [{"$fraction": x["q"]} for x in saved], "saved B differs")
        for item in saved:
            numerator, denominator = map(int, item["q"])
            floating = float.fromhex(item["binary64_hex"])
            need(floating.hex() == item["binary64_hex"]
                 and Fraction(*floating.as_integer_ratio()) == Fraction(numerator, denominator),
                 "saved binary64 differs from rational value")


def check_metadata(output, expected_execution_freeze, expected_science_freeze):
    root = Path(output).resolve()
    report = {"metadata_valid": False, "checks_completed": [],
              "scientific_reexecution": False, "independent_scientific_verifier": False,
              "origin_authentication": False,
              "null_budget_snapshot_means": "no explicit budget object captured; inspect full arguments, return and exception"}
    try:
        manifest = json.loads(read(root/"EVIDENCE_MANIFEST.json", 262144))
        need(manifest["schema"] == "semantic-exponential-evidence-manifest-v1", "evidence schema")
        entries, actual, total = manifest["files"], {}, 0
        need(type(entries) is list and len(entries) <= 128, "manifest entry budget")
        for entry in entries:
            name = entry["path"]
            path = root/name
            need(type(name) is str and not Path(name).is_absolute()
                 and ".." not in Path(name).parts and not path.is_symlink(), "manifest path")
            need(name not in actual and type(entry["bytes"]) is int
                 and 0 <= entry["bytes"] <= MAX_FILE, "manifest duplicate or byte bound")
            total += entry["bytes"]
            need(total <= MAX_TOTAL, "manifest total budget")
            raw = read(path)
            need(len(raw) == entry["bytes"] and digest(raw) == entry["sha256"], "artifact identity: "+name)
            actual[name] = raw
        report["checks_completed"].append("manifest and every listed raw artifact")
        for name, expected in (("source/once/EXECUTION_FREEZE.json", expected_execution_freeze),
                               ("source/science/SOURCE_FREEZE.json", expected_science_freeze)):
            need(digest(actual[name]) == expected, "frozen source manifest identity")
        execution = json.loads(actual["source/once/EXECUTION_FREEZE.json"])
        science = json.loads(actual["source/science/SOURCE_FREEZE.json"])
        need(execution["scientific_source_freeze_sha256"] == expected_science_freeze, "source chain")
        for name, entry in execution["files"].items():
            raw = actual["source/once/"+name]
            need(len(raw) == entry["bytes"] and digest(raw) == entry["sha256"], "archived runner source")
        for entry in science["files"]:
            raw = actual["source/science/"+entry["path"]]
            need(len(raw) == entry["bytes"] and digest(raw) == entry["sha256"], "archived scientific source")
        report["checks_completed"].append("both frozen source graphs, without importing them")
        result, worker = json.loads(actual["RUN_RESULT.json"]), json.loads(actual["WORKER_RESULT.json"])
        need(digest(actual["WORKER_RESULT.json"]) == result["worker_result_sha256"]
             and result["worker"] == worker, "worker receipt embedding")
        need(result["worker_process_starts"] == 1 and result["returncode"] == 0
             and result["source_unchanged"] and worker["source_unchanged"], "single completed unchanged-source worker")
        need(worker["source_before"] == worker["source_after"]
             == result["source_before"] == result["source_after"], "source snapshots differ")
        capture_lines = actual["CAPTURES.jsonl"].splitlines(keepends=True)
        event_lines = actual["EVENTS.jsonl"].splitlines(keepends=True)
        need(len(capture_lines) <= 20000 and len(event_lines) <= 20000, "record count budget")
        captures = [json.loads(raw) for raw in capture_lines]
        events = [json.loads(raw) for raw in event_lines]
        need(all(x["capture_id"] == i+1 for i, x in enumerate(captures)), "capture ordering")
        need(all(x["event_id"] == i+1 for i, x in enumerate(events)), "event ordering")
        calls = json.loads(actual["CALLS.json"])["calls"]
        summary = json.loads(actual["AUDIT_SUMMARY.json"])
        need(not summary["faults"] and not summary["active_calls"], "audit fault or unfinished call")
        need(summary["capture_records"] == len(captures) and summary["event_records"] == len(events)
             and summary["call_records"] == len(calls), "record totals")
        need(summary["persisted_records"] == {"captures": len(captures), "events": len(events)},
             "unpersisted record suffix")
        report["checks_completed"].append("complete persisted call/capture/event envelope")

        def captured(call, slot):
            reference = call[slot]
            index = reference["index"]-1
            need(0 <= index < len(captures), "capture reference range")
            raw, item = capture_lines[index], captures[index]
            need(digest(raw) == reference["sha256"] and len(raw) == reference["bytes"]
                 and item["call_id"] == call["call_id"] and item["slot"] == slot,
                 "call capture reference")
            return item["value"]

        observed = {name: [0, 0, 0] for name in EXPECTED}
        raised_positive_budget = 0
        event_stack = []
        for event in events:
            if event["kind"] == "call_begin":
                event_stack.append(event["call_id"])
            elif event["kind"] in ("original_returned", "original_raised"):
                need(event_stack and event_stack.pop() == event["call_id"], "nested event order")
        need(not event_stack, "unterminated event stack")
        beginnings = [e for e in events if e["kind"] == "call_begin"]
        endings = [e for e in events if e["kind"] in ("original_returned", "original_raised")]
        need(sorted(e["call_id"] for e in beginnings) == list(range(1, len(calls)+1))
             and sorted(e["call_id"] for e in endings) == list(range(1, len(calls)+1)),
             "each call needs exactly one begin and original terminal event")
        for event in beginnings+endings:
            call = calls[event["call_id"]-1]
            need(event["function"] == call["function"] and event["test_id"] == call["test_id"],
                 "event/call label or test mismatch")
        for index, call in enumerate(calls):
            need(call["call_id"] == index+1 and call["function"] in EXPECTED
                 and call["test_id"] in TESTS and call["invoked"], "call identity or invocation")
            parent = call["parent_id"]
            need(parent is None or type(parent) is int and 1 <= parent < call["call_id"], "parent call range")
            name = call["function"]
            observed[name][0] += 1
            captured(call, "arguments")
            captured(call, "arguments_after")
            terminal = call["original_terminal"]
            need(terminal in ("return", "raise"), "original terminal missing")
            observed[name][1 if terminal == "return" else 2] += 1
            captured(call, "return" if terminal == "return" else "exception")
            need(call["wrapper_terminal"] == ("return" if terminal == "return" else "original_raise"),
                 "original terminal was replaced")
            before, after = budget_values(call["budget_before"]), budget_values(call["budget_after"])
            if before is not None or after is not None:
                need(before is not None and after is not None and before["limit"] == after["limit"]
                     and after["used"] >= before["used"], "budget snapshot inconsistency")
                need(all(after["categories"].get(key, 0) >= value
                         for key, value in before["categories"].items()), "budget category decreased")
                raised_positive_budget += int(terminal == "raise" and after["used"] > 0)
            if name == "reference.exp_negative_bounds":
                need(parent is not None and calls[parent-1]["function"].startswith("profile."),
                     "unexpected reference caller")
        need({key: tuple(value) for key, value in observed.items()} == EXPECTED, "frozen original call plan differs")
        for name, (invoked, returned, raised) in observed.items():
            counts = summary["counts"][name]
            need(counts["attempts"] == counts["original_invocations"] == invoked
                 and counts["original_returns"] == counts["wrapper_returns"] == returned
                 and counts["original_raises"] == counts["wrapper_raises_original"] == raised
                 and counts["blocked_before_original"] == counts["evidence_failures"] == 0,
                 "independent counters differ")
        report.update(observed_original_counts=observed, frozen_expected_counts=EXPECTED,
                      total_original_invocations=len(calls),
                      observed_raises_with_positive_captured_budget=raised_positive_budget)
        report["checks_completed"].append("actual counters, frozen plan, nesting and visible budget snapshots")

        stored, readbacks, read_fields = {}, [], []
        for call in calls:
            if call["function"] == "storage.write_field_bytes" and call["original_terminal"] == "return":
                payload = raw_bytes(mapping(captured(call, "return"))["data"])
                record = call["disk_write"]
                need(actual[record["relative_path"]] == payload
                     and digest(payload) == record["sha256"], "actual writer file differs")
                stored[call["call_id"]] = (record, payload)
            if call["function"] == "storage.read_field_bytes":
                captured(call, "effective_arguments")
                record = call["disk_readback"]
                if not record["mapped"]:
                    need(record["original_arguments_preserved"], "unmapped reader arguments changed")
                    continue
                writer, payload = stored[record["writer_call_id"]]
                need(record["relative_path"] == writer["relative_path"]
                     and record["exact_bytes_equal"], "reader disk origin link")
                supplied = mapping(captured(call, "arguments"))
                effective = mapping(captured(call, "effective_arguments"))
                for arguments in (supplied, effective):
                    positional = sequence(arguments["args"])
                    node = positional[0] if positional else mapping(arguments["kwargs"])["raw"]
                    need(raw_bytes(node) == payload, "reader bytes replacement changed value")
                need(raw_bytes(captured(call, "disk_bytes_readback")) == payload,
                     "actual disk-read capture differs")
                readbacks.append(call["call_id"])
                if call["original_terminal"] == "return":
                    returned = mapping(captured(call, "return"))
                    need(raw_bytes(returned["canonical_bytes"]) == payload
                         and returned["representation_roundtrip_verified"]
                         and returned["stored_bytes_authenticated"] is False
                         and returned["disk_readback_performed"] is False, "reader own claims changed")
                    field = returned["field"]
                    compare_saved_field(json.loads(payload), field)
                    read_fields.append((call["test_id"], field, json.loads(payload)))
        expected_disk = {"write_attempts": 2, "writes_completed": 2,
                         "read_attempts": 3, "reads_completed": 3,
                         "equal_readbacks": 3, "reader_inputs_replaced": 3,
                         "reader_inputs_not_mapped": 8}
        need(len(stored) == 2 and len(readbacks) == 3 and len(read_fields) == 2
             and summary["disk_counts"] == expected_disk, "frozen disk-readback plan differs")
        saved_field = next(field for name, field, _ in read_fields if name == TESTS[2])
        verified = next(call for call in calls if call["test_id"] == TESTS[2]
                        and call["function"] == "profile.verify_candidate")
        verify_arguments = sequence(mapping(captured(verified, "arguments"))["args"])
        verify_return = mapping(captured(verified, "return"))
        need(verify_arguments[1] == saved_field and verify_return["selected"] == saved_field,
             "actual decoded candidate was not verified and selected")
        need(verify_return["accepted"] is True and verify_return["stored_bytes_authenticated"] is False,
             "accepted object or provenance claim differs")
        need(verify_return["nll_decrease_lower"] == {"$fraction": ["19223", "5242880"]}
             and verify_return["omega"] == {"$fraction": ["1", "64"]}
             and verify_return["squared_change"] == {"$fraction": ["21", "262144"]},
             "recorded pre-frozen values differ")
        general = next(doc for name, _, doc in read_fields if name == TESTS[6])
        need(general["beta"][0] == ["1", "3"], "general rational beta was not preserved")
        report["actual_disk_counts"] = summary["disk_counts"]
        report["checks_completed"].append("actual writer bytes, reader disk links, decoded Field and recorded values")

        need(worker["tests_run"] == 7 and [x["name"] for x in worker["tests"]] == TESTS
             and all(x["status"] == "passed" for x in worker["tests"])
             and worker["status"] == result["status"] == "functional_plan_passed",
             "seven-group result not complete/passed")
        need(len([e for e in events if e["kind"] == "test_started"]) == 7
             and len([e for e in events if e["kind"] == "test_finished"]) == 7,
             "test event count differs")
        for name in ("READY", "MIDPOINT", "FINAL"):
            checkpoint = json.loads(actual["CHECKPOINT_"+name+".json"])
            need(not checkpoint["active_calls"] and not checkpoint["faults"], "checkpoint state")
        report["checks_completed"].append("one seven-group run and three completed checkpoints")
        report["metadata_valid"] = True
        report["scope"] = "identity/trace/stored representations and recorded literals only; no field, gradient, exponential or test rerun"
    except BaseException as error:
        report["failure"] = {"type": type(error).__name__, "message": str(error)}
        report["unverified_or_missing_suffix"] = "unknown; no retry or scientific recomputation"
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--execution-freeze-sha256", required=True)
    parser.add_argument("--science-freeze-sha256", required=True)
    args = parser.parse_args()
    result = check_metadata(args.output, args.execution_freeze_sha256, args.science_freeze_sha256)
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["metadata_valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
