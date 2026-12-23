"""Offline 18-case audit/downloader integration; H owns this sole process."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time
import traceback

PLAN = {"cases": 18, "accept": 4, "reject": 14, "complete_record_verifications": 3,
        "fixture_opener_calls": 12, "deliberate_dns_audit_events": 13,
        "fixture_body_bytes": 459901, "real_network_or_model_calls": 0}


def need(ok, code):
    if not ok:
        raise ValueError(code)


def raw_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    need(len(raw) <= 1 << 20, "bounded_json_evidence")
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def identity(path, cap=524288):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
         "ordinary_bounded_identity")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(tuple(getattr(before, key) for key in fields) ==
         tuple(getattr(after, key) for key in fields) and len(raw) == before.st_size,
         "stable_read_identity")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def snapshot(source, freeze):
    names = set(freeze["files"]) | {"SOURCE_FREEZE.json"}
    actual = set()
    for path in source.rglob("*"):
        need(not path.is_symlink(), "no_source_links")
        if path.is_dir():
            continue
        actual.add(path.relative_to(source).as_posix())
    need(actual == names, "closed_unit_source_tree")
    result = {}
    for name, expected in freeze["files"].items():
        rel = Path(name)
        need(not rel.is_absolute() and ".." not in rel.parts, "relative_fixed_file")
        result[name] = identity(source / name)
        need(result[name] == expected, "frozen_source_bytes:" + name)
    return result


def load(name, path):
    need(name not in sys.modules, "fresh_unit_module")
    spec = importlib.util.spec_from_file_location(name, path)
    need(spec is not None and spec.loader is not None, "module_spec")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    for name in ("source-root", "output", "publication-receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "receipt-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    source, output = args.source_root.resolve(strict=True), args.output.resolve()
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
         sys.flags.optimize == 0 and __debug__, "fixed_stdlib_flags")
    need(not args.source_root.is_symlink() and source.is_dir(), "source_root")
    frozen = source / "SOURCE_FREEZE.json"
    need(identity(frozen)["sha256"] == args.freeze_sha256, "freeze_sha256")
    freeze = json.loads(frozen.read_bytes())
    need(freeze["schema"] == "hepta.omni.nvidia-audit.unit.freeze.v1" and
         freeze["plan"] == PLAN and len(freeze["files"]) == 10, "fixed_plan")
    before = snapshot(source, freeze)
    binary = Path(sys.executable).resolve(strict=True)
    runtime = {"executable": sys.executable, "resolved_executable": str(binary),
               "version": list(sys.version_info[:3]), "binary": identity(binary, 16 << 20)}
    need(runtime == freeze["runtime"], "fixed_runtime")
    receipt_pin = identity(args.publication_receipt, 65536)
    need(receipt_pin["sha256"] == args.receipt_sha256, "receipt_sha256")
    receipt = json.loads(args.publication_receipt.read_bytes())
    need(re.fullmatch("[0-9a-f]{40}", args.publication) and
         receipt["schema"] == "hepta.omni.nvidia-audit.unit-publication.v1" and
         receipt["commit"] == args.publication and receipt["source_freeze_sha256"] == args.freeze_sha256 and
         receipt["all_content_equal"] is True and receipt["all_git_blob_equal"] is True and
         type(receipt["actual_ref_exit_code"]) is int and receipt["actual_ref_exit_code"] == 0,
         "actual_publication")
    need(not output.is_relative_to(source) and not source.is_relative_to(output), "separate_output")
    output.mkdir(exist_ok=False)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    result = {"schema": "hepta.omni.nvidia-audit.unit-result.v1", "passed": False, "plan": PLAN,
              "publication": args.publication, "freeze_sha256": args.freeze_sha256,
              "publication_receipt": receipt_pin, "runtime_before": runtime, "source_before": before,
              "fixture_scope_only": True, "actual_exit_requires_H_terminal": True}
    rows, harness = [], None
    with (output / "CASES.jsonl").open("xb") as stream:
        def record(row):
            need(len(rows) < PLAN["cases"], "fixed_case_cap")
            raw = (json.dumps(row, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
            need(len(raw) <= 65536, "case_size")
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            rows.append(row)
        try:
            cases = load("ndu_nvidia_integration_cases", source / "integration_cases.py")
            need(len(cases.CASE_PLAN) == 18, "literal_case_count")
            harness = cases.AuditHarness()
            sys.addaudithook(harness.audit)
            load("full_common", source / "references/full_common.py")
            load("checkpoint_http", source / "references/checkpoint_http.py")
            wheels = load("ndu_reviewed_official_wheels", source / "references/official_wheels.py")
            old = load("ndu_old_import_policy", source / "references/import_policy_before.py")
            new = load("ndu_new_import_policy", source / "import_policy.py")
            result["work"] = cases.run(wheels, old, new,
                source / "references/nx_cugraph_cu13-26.6.0-py3-none-any.whl",
                output, record, harness, time.monotonic() + 45)
            need([r["name"] for r in rows] == [r[0] for r in cases.CASE_PLAN] and
                 all(r["passed"] is True for r in rows), "fixed_complete_case_order")
            result["passed"] = True
        except BaseException as exc:
            result.update(error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc())
        finally:
            try:
                result["source_after"] = snapshot(source, freeze)
                need(result["source_after"] == before and identity(frozen)["sha256"] == args.freeze_sha256,
                     "source_freeze_stable")
                result["runtime_after"] = identity(binary, 16 << 20)
                need(result["runtime_after"] == runtime["binary"], "runtime_stable")
                forbidden = sorted(n for n in sys.modules if n.split(".")[0] in
                    {"torch", "numpy", "transformers", "funasr", "tensorflow", "jax", "keras"})
                result["forbidden_framework_modules"] = forbidden
                need(not forbidden and harness is not None and not harness.real_operation_attempts,
                     "offline_no_framework_calls")
            except BaseException:
                result["passed"] = False
                result["final_verification_error"] = traceback.format_exc()
    result.update(cases=len(rows), passed_cases=sum(r["passed"] is True for r in rows),
                  actual_framework_imports=len(result.get("forbidden_framework_modules", [])),
                  actual_model_calls=0, real_operation_attempts=None if harness is None else harness.real_operation_attempts,
                  deliberate_dns_audit_events=None if harness is None else harness.deliberate_dns_events,
                  elapsed_wall_ns=time.monotonic_ns()-started, elapsed_cpu_ns=time.process_time_ns()-cpu,
                  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    raw_json(output / "RESULT.json", result)
    members = {p.relative_to(output).as_posix(): identity(p, 1 << 20)
               for p in sorted(output.rglob("*")) if p.is_file()}
    raw_json(output / "MANIFEST.json", {"schema": "hepta.omni.nvidia-audit.unit-manifest.v1", "members": members})
    print(json.dumps({"passed": result["passed"], "cases": len(rows)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
