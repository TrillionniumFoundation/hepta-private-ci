"""Read and verify one complete saved information-oracle run; no candidate import."""
import hashlib
import json
import zipfile
from fractions import Fraction as F
from pathlib import Path

ROOT = Path("/home/agent/ndu-r399-root-v13")
checks = 0


def need(ok, label):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(label)


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def rational(value):
    return F(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))


archive = (ROOT / "Information_Partition_Original_v1.zip").read_bytes()
need(pin(archive) == {"bytes": 23574,
     "sha256": "a6891fd069b49e2c71e0e116a62da10bd41c63b8ae493558eb7bf7fdad8cacf5"}, "archive")
with zipfile.ZipFile(ROOT / "Information_Partition_Original_v1.zip") as z:
    need(set(z.namelist()) == {"actual/START.json", "actual/RESULT.json", "actual/FINISH.json",
                              "outer/stdout.original.log", "outer/stderr.original.log",
                              "original_executor.json"}, "all original members")
    start, result, finish = [json.loads(z.read("actual/" + n + ".json"))
                              for n in ("START", "RESULT", "FINISH")]
    stdout = json.loads(z.read("outer/stdout.original.log"))
    need(z.read("outer/stderr.original.log") == b"", "original stderr")
    need(stdout["accepted"] and result["status"] == finish["status"] == "PASS", "owner returned")
    need(result["first_error"] is None and not result["secondary_errors"]
         and not result["signals"], "no owner error")
    for name in ("START.json", "RESULT.json", "FINISH.json"):
        need(pin(z.read("actual/" + name)) == {k: stdout["outputs"][name][k]
             for k in ("bytes", "sha256")}, "whole original " + name)
    for name in ("START.json", "RESULT.json"):
        row = finish["outputs"][name]
        need(row["status"] == "DURABLE_COMPLETE" and row["file_fsynced"]
             and row["file_closed"] and row["parent_fsynced"] and row["parent_closed"],
             "complete original retention")
    need(start["before"] == result["before"], "exact admitted start")
    need(set(result["before"]) == set(result["after"]), "before/after closure")
    for name, before in result["before"].items():
        after = result["after"][name]
        need(before["status"] == after["status"] == "READ_RETURNED"
             and before["actual"] == after["actual"]
             and before["before"] == after["before"] == after["after_fd"]
             == after["after_path"], "original unchanged source " + name)
    for name, used in result["use"].items():
        key = "input" if name == "input" else "source:" + name + ".py"
        need(used["status"] == "READ_RETURNED"
             and used["actual"] == result["before"][key]["actual"], "bytes used")
    need(result["project_modules_entered"] == result["project_modules_returned"] == 5
         and result["task_entered"] == result["task_returned"] == 1, "one actual entry")
    work = result["work"]
    need(work == result["returned_summary"] and work["status"] == "COMPLETE", "full work retained")
    need(len(work["checks"]) == 173 and all(x["passed"] for x in work["checks"]), "all original checks")
    expected = {"constructor_attempts": 7, "constructor_returns": 3, "admission_refusals": 4,
                "oracle_attempts": 10, "oracle_returns": 9, "work_refusals": 1,
                "policy_evaluations_returned": 26, "reference_moment_calls": 26,
                "reference_center_calls": 8, "candidate_arithmetic_operations": 913,
                "maximum_candidate_fraction_bits": 7, "model_calls": 0,
                "old_solve_calls": 0, "old_bellman_calls": 0, "root_calls": 0}
    for key, value in expected.items():
        need(work[key] == value, "observed count " + key)
    cases = work["cases"]
    need(len(cases) == 7, "fixed information cases")
    for case in cases:
        j = case["journal"]
        need(j["physical_information_admitted"] is False
             and j["physical_law_admitted"] is False
             and j["action_completeness_admitted"] is False, "declared information only")
        need(sum(len(c["policies"]) for c in j["calls"])
             == j["policy_evaluations_returned"], "complete policy prefix")
        for call in j["calls"]:
            for policy in call["policies"]:
                need(policy["status"] == "RETURNED" and "law_return" in policy
                     and "assignment" in policy and "choices" in policy, "full evaluated plan retained")
    hidden = cases[0]["invocations"][-1]["returned_result"]
    visible = cases[1]["invocations"][-1]["returned_result"]
    need(rational(hidden["value"]) == F(15, 32)
         and rational(visible["value"]) == F(31, 32), "information-sensitive center extrema")
    need(hidden["policy_count"] == 2 and visible["policy_count"] == 4, "legal policy classes")
    need(cases[-1]["journal"]["calls"][1]["policies"] == []
         and cases[-1]["journal"]["calls"][0]["status"] == "COMPLETE",
         "budget refusal preserves complete earlier return")
    report = {"schema": "hepta.information-partition.saved-review.v1",
              "status": "COMPLETE_ORIGINAL_VERIFIED", "checks": checks,
              "original_checks": 173, "observed_counts": expected,
              "hidden_center": ["15", "32"], "visible_center": ["31", "32"],
              "cases": [{"id": c["id"], "status": c["status"],
                         "policy_evaluations": c["journal"]["policy_evaluations_returned"]}
                        for c in cases],
              "original_result": pin(z.read("actual/RESULT.json")),
              "archive": pin(archive), "old_solver_or_model_replays": 0,
              "new_candidate_imports": 0, "new_solver_calls": 0}
    with (ROOT / "INFORMATION_SAVED_ORIGINAL_REVIEW.json").open("xb") as f:
        f.write((json.dumps(report, indent=2, sort_keys=True) + "\n").encode())
    print(json.dumps(report, sort_keys=True))
