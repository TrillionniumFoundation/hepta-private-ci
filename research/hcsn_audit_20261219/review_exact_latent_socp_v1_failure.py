"""Read-only review of the retained V1 dependency failure; no numerical solve."""

import argparse
from email.parser import BytesParser
import gzip
import hashlib
import io
import json
from pathlib import Path
import tarfile
import time
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected-tool-sha256", required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    own_bytes = Path(__file__).read_bytes()
    if sha(own_bytes) != args.expected_tool_sha256:
        raise ValueError("audit tool hash mismatch")
    destination = root / "failure_audit_v1"
    destination.mkdir(exist_ok=False)
    start = time.perf_counter()
    checks = []

    def check(name, passed, detail=None):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    preparation_path = root / "preparation.json"
    preparation = json.loads(preparation_path.read_text())
    result_root = root / "qualification_v1"
    summary = json.loads((result_root / "summary.json").read_text())
    jobs_path = root / "remote_jobs.json"
    jobs = json.loads(jobs_path.read_text())
    paths = [preparation_path, jobs_path]
    paths += [root / "src" / entry["path"] for entry in preparation["source_files"]]
    paths += sorted(path for path in result_root.rglob("*") if path.is_file())
    wheel_path = Path(preparation["wheel"]["path"])
    paths.append(wheel_path)
    before = {str(path.relative_to(root)): {"bytes": path.stat().st_size,
                                           "sha256": sha(path.read_bytes())}
              for path in paths}
    check("failure_status", summary["status"] == "preflight_failed")
    check("failure_is_cffi", summary["exception_type"] == "ModuleNotFoundError"
          and summary["reason"] == "No module named 'cffi'")
    check("zero_declared_solver_calls", summary["solver_calls"] == 0)
    check("zero_executed_cases", summary["executed_cases"] == 0)
    check("qualification_not_reported_passed", summary["qualification_passed"] is False)
    protocol_bytes = (result_root / "protocol_v1.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    expected_ids = [case["id"] for case in protocol["cases"]]
    check("all_twelve_unexecuted", len(expected_ids) == 12
          and summary["unexecuted_case_ids"] == expected_ids)
    check("no_case_directories", not any((result_root / name).exists() for name in expected_ids))
    check("no_numerical_array_shards", not list(result_root.rglob("*.npz")))
    check("no_qualification_check_directory", not (result_root / "qualification_checks").exists())
    check("exit_two_without_timeout", jobs["qualification"]["terminal"]["exit_code"] == 2
          and not jobs["qualification"]["terminal"]["timed_out"])
    check("complete_durable_process_output",
          jobs["qualification"]["terminal"]["output_complete"]
          and jobs["qualification"]["terminal"]["output_durable"])
    terminal = json.loads(jobs["qualification"]["stdout"])
    terminal_copy = dict(terminal)
    terminal_copy.pop("ledger_after_manifest")
    terminal_copy.pop("wall_seconds_after_manifest")
    check("stdout_and_summary_agree", terminal_copy == summary)
    check("no_stderr", jobs["qualification"]["stderr"] == "")
    for expected in preparation["source_files"]:
        actual = before["src/" + expected["path"]]
        check("source:" + expected["path"], actual["bytes"] == expected["bytes"]
              and actual["sha256"] == expected["sha256"])
    base = root / "src/research/hcsn_continuation_20261218/inverse_target_learning/exact_latent_socp"
    manifest_bytes = (base / "FROZEN_SOURCES_V1.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    check("manifest_identity", sha(manifest_bytes) == summary["declared_manifest_sha256"]
          == preparation["manifest_sha256"])
    check("frozen_source_identity_is_complete", summary["source_identity"]["files"] == manifest["files"])
    check("protocol_copy_identity", protocol_bytes == (base / "protocol_v1.json").read_bytes())
    check("original_wheel_identity", sha(wheel_path.read_bytes()) == preparation["wheel"]["expected_sha256"])
    vendor = result_root / "vendor"
    extracted = {}
    with zipfile.ZipFile(wheel_path) as archive:
        names = [name for name in archive.namelist() if not name.endswith("/")]
        for name in names:
            raw = archive.read(name)
            target = vendor / name
            check("wheel_entry:" + name, target.is_file() and target.read_bytes() == raw)
            extracted[name] = {"bytes": len(raw), "sha256": sha(raw)}
        metadata = BytesParser().parsebytes(archive.read("clarabel-0.11.1.dist-info/METADATA"))
    vendor_names = sorted(str(path.relative_to(vendor)) for path in vendor.rglob("*") if path.is_file())
    check("vendor_has_exact_wheel_members", vendor_names == sorted(extracted))
    check("cffi_is_declared_requirement", sorted(metadata.get_all("Requires-Dist")) == ["cffi", "numpy", "scipy"])
    check("no_runtime_dependency_success_record", not (result_root / "dependencies_runtime.json").exists())
    ledger = terminal["ledger_after_manifest"]
    check("nonnegative_accounting", all(value >= 0 for value in ledger["phase_seconds"].values())
          and ledger["unclassified_seconds"] >= 0)
    after = {str(path.relative_to(root)): {"bytes": path.stat().st_size,
                                          "sha256": sha(path.read_bytes())}
             for path in paths}
    check("all_read_files_unchanged", before == after)
    report = {"schema": "hcsn.exact-latent-socp.failure-audit.v1",
              "audit_tool_sha256": sha(own_bytes), "source_commit": preparation["source_commit"],
              "manifest_sha256": preparation["manifest_sha256"], "checks": checks,
              "passed_checks": sum(check["passed"] for check in checks),
              "failed_checks": sum(not check["passed"] for check in checks),
              "qualification_cases": {"passed": 0, "failed": 0, "unexecuted": 12},
              "numerical_array_audit": "not_applicable_no_arrays_or_solver_calls",
              "numerical_qualification_passed": False,
              "read_files": before, "read_file_count": len(before),
              "wheel_requires_dist": metadata.get_all("Requires-Dist"),
              "internal_runner_wall_seconds": terminal["wall_seconds_after_manifest"],
              "preparation_wall_seconds": json.loads(jobs["preparation"]["stdout"])["wall_seconds_after_receipt"],
              "wall_seconds_before_report": time.perf_counter() - start}
    report_path = destination / "FAILURE_AUDIT.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    bundle_path = destination / "exact_latent_socp_v1_failure.tar.gz"
    members = [(str(path.relative_to(root)), path.read_bytes()) for path in paths]
    members += [("failure_audit_v1/FAILURE_AUDIT.json", report_path.read_bytes()),
                ("tools/prepare.py", Path("/tmp/hcsn_socp_prepare_032e6bc9.py").read_bytes()),
                ("tools/review_failure.py", own_bytes)]
    with bundle_path.open("xb") as output, gzip.GzipFile(fileobj=output, mode="wb", mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as archive:
            for name, data in sorted(members):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(data), 0o644, 0
                archive.addfile(info, io.BytesIO(data))
    receipt = {"bundle": str(bundle_path), "bundle_bytes": bundle_path.stat().st_size,
               "bundle_sha256": sha(bundle_path.read_bytes()), "bundle_members": len(members),
               "report_sha256": sha(report_path.read_bytes()), "passed_checks": report["passed_checks"],
               "failed_checks": report["failed_checks"],
               "wall_seconds_after_bundle": time.perf_counter() - start}
    (destination / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))
    return 0 if report["failed_checks"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
