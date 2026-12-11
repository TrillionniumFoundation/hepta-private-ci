"""Read existing schema evidence; execute no archived source, model, or task."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path


EXPECTED_OCI_FAILURES = {
    "null OCI layer descriptor is refused",
    "unsupported OCI layer media type is refused",
    "malformed OCI layer digest is refused",
    "fractional OCI layer size is refused",
    "OCI rootfs layer denominator must match",
}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def identity(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"bytes": path.stat().st_size, "sha256": digest}


def read(path):
    return json.loads(path.read_bytes())


def check_source(root, pins):
    for name, pin in pins.items():
        require(identity(root / name) == pin, "source bytes differ: " + name)


def costs(receipt):
    require(all(isinstance(receipt[key], (float, int)) and math.isfinite(receipt[key])
                and receipt[key] >= 0 for key in ("wall_seconds", "child_cpu_seconds")),
            "invalid scoped parser/control timing")


def controls(path, expected_pass, expected_fail):
    report = read(path)
    cases = report.get("cases", report.get("checks"))
    require(isinstance(cases, list) and len(cases) == expected_pass + expected_fail,
            "control denominator")
    require(len({row["name"] for row in cases}) == len(cases), "duplicate control names")
    actual = Counter(row["status"] for row in cases)
    require(actual == Counter({"PASS": expected_pass, "FAIL": expected_fail}), "actual control outcomes")
    require(report["passed"] == expected_pass and report["failed"] == expected_fail, "control summary")
    require(all(row["fixture_only"] is True for row in cases), "positive fixture scope")
    require(all(report[key] == 0 for key in ("task_executions", "model_executions", "native_executions")),
            "unexpected execution scope")
    return report, cases


def run(args):
    original_files = {p.relative_to(args.input).as_posix(): identity(p)
                      for p in args.input.rglob("*") if p.is_file() and p.name != "verify_evidence.py"}
    a = read(args.input / "TASK_SCHEMA_READBACK.json")
    command = read(args.input / "TASK_SCHEMA_READ_COMMAND.json")
    before = read(args.input / "SOURCE_BEFORE.json")
    require(command["exit_code"] == 0 and command["source_before"] == before == command["source_after"],
            "original A execution/source receipt")
    costs(command)
    check_source(args.source, before)
    require(a["source"]["revision"] == "bb94ed9e39bbeb96a7fcbfb533b80f25a7fd59cb"
            and a["source"]["bytes"] == 43644473
            and a["source_sha256"] == "60569cea74bb281f7a5579467436a2bc1932c6e0c5f2f7fa0d084392abd9ad97",
            "fixed original task source")
    require(identity(args.parquet) == {"bytes": 43644473, "sha256": a["source_sha256"]}, "raw Parquet identity")
    require(identity(args.node)["sha256"] == a["runtime"]["executable_sha256"], "original Node executable")
    require(a["reader_sha256"] == before["read_task_schema.mjs"]["sha256"]
            and a["schema_reader_sha256"] == before["task_schema.mjs"]["sha256"]
            and a["decoder_pins_sha256"] == before["READ_PINS.json"]["sha256"], "reader custody")
    records = a["records"]
    require(len(records) == a["total_rows"] == 2438, "all task rows retained")
    require([r["physical_row"] for r in records] == list(range(2438)), "physical row order")
    require(len({r["instance_id"] for r in records}) == a["distinct_instance_ids"] == 2438,
            "distinct original IDs")
    actual_errors = Counter(error for row in records for error in row["errors"])
    require(actual_errors == {"PASS_TO_PASS:EMPTY_TEST_LIST": 210}
            and a["error_row_counts"] == dict(actual_errors), "all original errors retained")
    require(sum(not row["errors"] for row in records) == a["schema_valid_rows"] == 2228
            and a["schema_invalid_rows"] == 210 and a["duplicate_instance_groups"] == [], "schema denominators")
    for row in records:
        require(row["source_sha256"] == a["source_sha256"] and row["overlapping_test_names"] == 0,
                "task row source/scope")
        for field in ("FAIL_TO_PASS", "PASS_TO_PASS"):
            tests = row["tests"][field]
            require(tests["representation"] == "array" and tests["invalid_name_count"] == 0
                    and tests["duplicate_entries"] == 0, "original test-list schema")
            expected = ["EMPTY_TEST_LIST"] if tests["parsed_count"] == 0 else []
            require(tests["errors"] == expected and (field != "FAIL_TO_PASS" or tests["parsed_count"] > 0),
                    "test-list error/count relationship")
    require(a["gold_patch_column_decoded"] is False and a["admitted_tasks"] == 0
            and a["authority"] == "DENY_ALL", "A authority remains denied")

    red = args.input / "OCI_RED"
    green = args.input / "OCI_GREEN"
    red_receipt = read(red / "EXECUTION.json")
    red_report, red_cases = controls(red / "ORIGINAL.log", 24, 5)
    require(red_receipt["exit_code"] == 1, "baseline is actual control failure")
    require({c["name"] for c in red_cases if c["status"] == "FAIL"} == EXPECTED_OCI_FAILURES,
            "baseline exact failures")
    require(all("AssertionError" in c["reason"] for c in red_cases if c["status"] == "FAIL"),
            "a compile/setup failure cannot count as the baseline")
    costs(red_receipt)
    check_source(red, red_receipt["source"])
    require(identity(red / "bind_evaluation.mjs")["sha256"] ==
            "fbc500d9d2cef9231d2097685446101a71f6dad0b26e9982dbff74e3518aacb4", "original B source")
    green_reports = {}
    for name, passed in (("binding", 29), ("schema", 7)):
        receipt = read(green / (name + ".COMMAND.json"))
        report, cases = controls(green / (name + ".log"), passed, 0)
        require(receipt["exit_code"] == 0, "candidate control exit")
        costs(receipt)
        check_source(green, receipt["source"])
        check_source(args.source, receipt["source"])
        green_reports[name] = {"passed": passed, "failed": 0, "receipt": receipt}
        if name == "binding":
            require([c["name"] for c in cases] == [c["name"] for c in red_cases], "same red/green controls")
    for name in ("task_schema.mjs", "binding_controls.mjs"):
        require((red / name).read_bytes() == (green / name).read_bytes(), "red/green control source changed")
    require(identity(green / "bind_evaluation.mjs") != identity(red / "bind_evaluation.mjs"), "actual B correction")
    require(all(identity(args.input / name) == pin for name, pin in original_files.items()), "original evidence changed")
    result = {
        "schema": "hepta.task-binding-independent-evidence.v1", "status": "VERIFIED_SCHEMA_EVIDENCE",
        "authority": "DENY_ALL", "task_executions": 0, "model_executions": 0, "native_executions": 0,
        "admitted_tasks": 0, "reader": identity(Path(__file__)), "original_files": original_files,
        "A": {"rows": 2438, "distinct_ids": 2438, "schema_valid": 2228, "schema_refused": 210,
              "original_read_receipt": command, "original_node": identity(args.node)},
        "B": {"original": identity(red / "bind_evaluation.mjs"), "corrected": identity(green / "bind_evaluation.mjs")},
        "C": {"baseline_passed": 24, "baseline_failed": 5, "original_baseline_receipt": red_receipt,
              "exact_baseline_failures": sorted(EXPECTED_OCI_FAILURES), "candidate": green_reports},
        "scope": "Artifact and source identity readback; raw Parquet hashed without re-decoding; no task evaluation",
        "limits": ["Original declared row summaries are independently counted, not a second Parquet implementation",
                   "Empty PASS_TO_PASS is an intra-task test-list restriction, not Cell retention evidence",
                   "B/C positive fixtures are metadata schemas, not authenticated producer/meter operations"],
    }
    with args.output.open("x") as target:
        json.dump(result, target, indent=2, sort_keys=True, allow_nan=False)
        target.write("\n")
    print(json.dumps({"status": result["status"], "A_rows": 2438, "A_schema_refused": 210,
                      "B_baseline": "24 PASS / 5 FAIL", "B_corrected": "29 PASS / 0 FAIL",
                      "A_controls": "7 PASS / 0 FAIL", "new_task_or_model_executions": 0}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("input", "source", "parquet", "node", "output"):
        parser.add_argument("--" + argument, type=Path, required=True)
    run(parser.parse_args())
