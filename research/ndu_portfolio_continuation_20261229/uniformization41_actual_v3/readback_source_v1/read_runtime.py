"""Read saved transport and scientific records; reuse only the frozen stdlib result reader."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(sys.argv[1])
ORIGINALS = ROOT / "originals"
OUTPUT = ROOT / "readback_v1"
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError("READBACK_DEADLINE")))
signal.alarm(60)
started = time.monotonic()
checks = []

def check(value, code, detail=None):
    checks.append({"name": code, "passed": bool(value), "detail": detail})
    if not value:
        raise ValueError(code)

def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read(relative):
    return json.loads((ORIGINALS / relative).read_bytes())

def dump(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    os.chmod(path, 0o600)
    return identity(path)

before = {p.relative_to(ORIGINALS).as_posix(): identity(p)
          for p in sorted(ORIGINALS.rglob("*")) if p.is_file()}
run = read("RUN_FREEZE_V1.json")
receipt = read("actual/RUN_RECEIPT.json")
manifest = read("actual/ARTIFACT_MANIFEST.json")
packet = read("PACKET.json")
check(identity(ORIGINALS / "RUN_FREEZE_V1.json") ==
      {"bytes": 19511, "sha256": "5b8e79a030c9d8bb82c270681a1709cfc0bc530b9db6a99e634fd9f5718c1659"},
      "frozen_run_exact")
check(identity(ORIGINALS / "PACKET.json") ==
      {"bytes": 621726, "sha256": "7b2787c20391467673c864ded50fb7f65d726ba2aff46d2fced70baa2b6b4555"},
      "frozen_packet_exact")
check(len(packet["files"]) == 80, "eighty_packet_members")
for row in packet["files"]:
    raw = row["text"].encode()
    check({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} ==
          {k: row[k] for k in ("bytes", "sha256")} and
          (ORIGINALS / row["path"]).read_bytes() == raw, "packet_member_exact", row["path"])
static_names = {"PACKET.json", "PUBLIC_SOURCE.py"} | {r["path"] for r in packet["files"]}
check({name for name in before if not name.startswith("actual/")} == static_names,
      "exact_static_original_set")
for field, prefix in (("source_originals", "science_source"), ("transport_files", "transport"),
                      ("transport_support_files", "transport"), ("prerequisites", "prerequisites")):
    for name, expected in run[field].items():
        check(identity(ORIGINALS / prefix / name) == expected,
              "run_frozen_source_identity", field + ":" + name)
check(receipt["source_before"] == receipt["source_after"] == run["source_originals"],
      "fifty_source_before_after")
check(receipt["transport_before"] == receipt["transport_after"], "transport_before_after")
check(receipt["request_id"] == run["request_id"] ==
      "ndu-uniformization41-ca8ebade3ce1-v3", "same_request")
for key in ("scientific_launch_attempted", "scientific_process_created", "scientific_passed",
            "complete_tree_quiescent", "passed_before_final_exit", "retention_validation_completed"):
    check(receipt[key] is True, "run_gate", key)
check(receipt["primary"] is None and receipt["secondary"] == [], "no_run_primary_or_secondary")
check(receipt["aggregate_cgroup_memory_verified"] is False and
      receipt["aggregate_cgroup_memory_bytes"] is None, "aggregate_memory_unknown_preserved")
sup = receipt["supervision"]
check(sup["passed"] is True and sup["scientific_exit_code"] == 0 and
      sup["scientific_timeout"] is False and sup["complete_tree_quiescent"] is True and
      sup["cleanup"]["complete"] is True and sup["subreaper_readback"] is True and
      sup["leader_left_descendants"] is False, "actual_supervision_and_echild")
check(sup["error"] is None and sup["scientific_seconds"] < 260 and
      any(r["pid"] == sup["scientific_leader_pid"] and r["returncode"] == 0
          for r in sup["all_reaped"]), "leader_reaped_zero")
environment = receipt["environment"]
check(environment["python_binary"] == run["python_binary"] and environment["python"] == "3.12.3"
      and environment["affinity"] == [run["selected_cpu"]] and
      environment["rlimit_as"] == [536870912, 536870912], "actual_frozen_environment")
actual = {name[len("actual/"):]: value for name, value in before.items()
          if name.startswith("actual/")}
expected_members = {r["path"]: {k: r[k] for k in ("bytes", "sha256")}
                    for r in manifest["files_excluding_self"]}
check({k: v for k, v in actual.items() if k != "ARTIFACT_MANIFEST.json"} ==
      expected_members, "complete_actual_manifest_members")
check(manifest["files_including_self"] == len(actual) == 71 and
      manifest["bytes_including_self"] == sum(x["bytes"] for x in actual.values()),
      "actual_inclusive_file_and_byte_counts")
for key in ("complete_tree_quiescent", "scientific_passed", "passed_before_final_exit"):
    check(manifest[key] is True, "manifest_gate", key)
check(manifest["primary"] is None and manifest["secondary"] == [], "manifest_first_error_empty")
check(len(actual) <= 160 and sum(x["bytes"] for x in actual.values()) <= 41943040,
      "actual_caps")

# Only these two already reviewed metadata readers are imported; no scientific source directory
# is added to sys.path and no candidate or reference computation is called.
modules_before = set(sys.modules)
sys.path.insert(0, str(ORIGINALS / "transport"))
for name in ("actions_io", "result_checks"):
    check(identity(ORIGINALS / "transport" / (name + ".py")) == run["transport_files"][name + ".py"],
          "exact_reused_metadata_reader", name)
    spec = importlib.util.spec_from_file_location(name, ORIGINALS / "transport" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
reader = sys.modules["result_checks"]
reader.require = lambda value, code: check(value, "saved_result_reader:" + code)
science_checks = reader.validate_completed(ORIGINALS / "actual/science", run, 0)
check(science_checks == receipt["science_checks"], "saved_science_checks_exact_reproduction")
new_modules = sorted(set(sys.modules) - modules_before)
check(not any(name.startswith(("finite_uniformization", "uniformization_block_reference",
                               "uniformization_qualification")) for name in new_modules),
      "no_scientific_module_imports")
after = {p.relative_to(ORIGINALS).as_posix(): identity(p)
         for p in sorted(ORIGINALS.rglob("*")) if p.is_file()}
check(before == after and len(after) == 153, "all_originals_after_exact")
host_flows = []
for name in ("EXECUTE.stdout.json", "EXECUTE.stderr.log", "COLLECT.stdout.json",
             "COLLECT.stderr.log", "PLAN_QIQIAN.stdout.json", "PLAN_SUNFO_FAILED.stdout.json"):
    host_flows.append({"path": name, **identity(ROOT / "private_control" / name)})
host_bytes = sum(x["bytes"] for x in host_flows)
check(host_bytes <= run["caps"]["host_text_bytes"], "measured_host_cli_stream_cap")
q = read("actual/science/QUALIFICATION.json")
report = {"schema": "hepta.uniformization41.runtime-readback.v1", "passed": True,
          "checks": checks, "originals_before": before, "originals_after": after,
          "saved_science_checks": science_checks, "qualification_original": q,
          "transport_original": receipt, "new_imported_modules": new_modules,
          "reused_reader_scope": "Original stdlib structural reader only; no independent numerical recomputation",
          "readback_candidate_calls": 0, "readback_reference_calls": 0,
          "host_cli_streams": host_flows, "host_cli_stream_bytes": host_bytes,
          "elapsed_seconds": time.monotonic() - started}
report_pin = dump(OUTPUT / "RUNTIME_READBACK_V1.json", report)
summary = {"schema": "hepta.uniformization41.actual-summary.v3",
           "status": "RUNTIME_ORIGINAL_READBACK_PASS_PENDING_INDEPENDENT_REVIEW",
           "request_id": run["request_id"], "scientific_status": q["status"],
           "candidate_calls": q["candidate_calls"], "positive_returns": q["positive_returns"],
           "expected_rejections": q["expected_rejections"], "reference_calls": q["reference_calls"],
           "candidate_attempts": q["candidate_attempts"],
           "candidate_positive_terms": q["candidate_positive_terms"],
           "reference_operations": q["reference_operations"],
           "case_coverage": q["case_coverage"], "source_files": len(run["source_originals"]),
           "packet_members": len(packet["files"]), "archive_original_files": len(before),
           "archive_original_bytes": sum(x["bytes"] for x in before.values()),
           "science_files": science_checks["files"], "science_bytes": science_checks["bytes"],
           "actual_files": len(actual), "actual_bytes": sum(x["bytes"] for x in actual.values()),
           "host_cli_stream_bytes": host_bytes, "complete_tree_quiescent": True,
           "scientific_exit_code": sup["scientific_exit_code"],
           "scientific_seconds": sup["scientific_seconds"],
           "transport_seconds_before_receipt": receipt["elapsed_before_receipt"],
           "aggregate_memory_verified": False, "physical_cost": None, "natural_calibration": None,
           "full_failure_branch_coverage": False, "preexpired_deadline_only": True,
           "qualification": before["actual/science/QUALIFICATION.json"],
           "run_receipt": before["actual/RUN_RECEIPT.json"], "readback_report": report_pin,
           "readback_checks": len(checks), "new_scientific_calls": 0}
summary_pin = dump(OUTPUT / "SUMMARY_V3.json", summary)
signal.alarm(0)
print(json.dumps({"report": report_pin, "summary": summary_pin, "checks": len(checks),
                  "scientific_status": q["status"], "originals_unchanged": True}, sort_keys=True))
