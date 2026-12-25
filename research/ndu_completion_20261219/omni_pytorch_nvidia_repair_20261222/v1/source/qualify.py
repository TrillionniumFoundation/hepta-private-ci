"""One pre-frozen, offline 40-case qualification; H owns this only process."""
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

PLAN = {"nvidia": 20, "backend": 20, "total": 40,
        "nvidia_accept": 6, "nvidia_reject": 14,
        "backend_official_ast": 7, "backend_guard_accept": 4, "backend_guard_reject": 9}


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
    p = argparse.ArgumentParser()
    for key in ("source-root", "output", "publication-receipt"):
        p.add_argument("--" + key, type=Path, required=True)
    for key in ("freeze-sha256", "publication", "receipt-sha256"):
        p.add_argument("--" + key, required=True)
    args = p.parse_args()
    source = args.source_root.resolve(strict=True)
    output = args.output.resolve()
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
         sys.flags.optimize == 0 and __debug__, "isolated_stdlib_unit_flags")
    need(not args.source_root.is_symlink() and source.is_dir(), "fixed_source_root")
    freeze_path = source / "SOURCE_FREEZE.json"
    need(identity(freeze_path)["sha256"] == args.freeze_sha256, "freeze_sha256")
    freeze = json.loads(freeze_path.read_bytes())
    need(freeze["schema"] == "hepta.omni.pytorch-nvidia.unit.freeze.v1" and
         freeze["plan"] == PLAN and len(freeze["files"]) == 10, "fixed_unit_plan")
    before = snapshot(source, freeze)
    binary = Path(sys.executable).resolve(strict=True)
    runtime = {"executable": sys.executable, "resolved_executable": str(binary),
               "version": list(sys.version_info[:3]), "binary": identity(binary, 16 << 20)}
    need(runtime == freeze["runtime"], "actual_fixed_interpreter")
    receipt_pin = identity(args.publication_receipt, 65536)
    need(receipt_pin["sha256"] == args.receipt_sha256, "publication_receipt_sha256")
    receipt = json.loads(args.publication_receipt.read_bytes())
    need(re.fullmatch("[0-9a-f]{40}", args.publication) and
         receipt["schema"] == "hepta.omni.pytorch-nvidia.unit-publication.v1" and
         receipt["commit"] == args.publication and receipt["source_freeze_sha256"] == args.freeze_sha256 and
         receipt["all_content_equal"] is True and receipt["all_git_blob_equal"] is True and
         type(receipt["actual_ref_exit_code"]) is int and receipt["actual_ref_exit_code"] == 0,
         "actual_source_publication")
    need(not output.is_relative_to(source) and not source.is_relative_to(output), "separate_output")
    output.mkdir(exist_ok=False)
    calls, rows = [], []
    def audit(event, values):
        if event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"):
            calls.append(event)
            raise RuntimeError("offline_unit_forbidden_runtime_operation:" + event)
    sys.addaudithook(audit)
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    result = {"schema": "hepta.omni.pytorch-nvidia.unit-result.v1", "passed": False, "plan": PLAN,
              "publication": args.publication, "source_freeze_sha256": args.freeze_sha256,
              "publication_receipt": receipt_pin, "runtime_before": runtime, "source_before": before,
              "actual_framework_imports": 0, "actual_model_forwards": 0, "fixture_scope_only": True}
    with (output / "CASES.jsonl").open("xb") as stream:
        def record(row):
            need(len(rows) < 40, "fixed_case_cap")
            raw = (json.dumps(row, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
            need(len(raw) <= 65536, "case_record_bound")
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            rows.append(row)
        try:
            nvidia = load("ndu_unit_nvidia_cases", source / "nvidia_cases.py")
            backend = load("ndu_unit_backend_cases", source / "backend_cases.py")
            candidate = load("ndu_unit_official_wheels", source / "references/official_wheels.py")
            need(len(nvidia.NVIDIA_PLAN) == 20 and len(backend.BACKEND_PLAN) == 20,
                 "literal_case_counts")
            nvidia.run(candidate, source / "references/nx_cugraph_cu13-26.6.0-py3-none-any.whl",
                       output, record)
            backend.run((source / "references/worker.py").read_text(),
                        (source / "references/transformers_import_utils.py").read_text(),
                        (source / "references/transformers_image_transforms.py").read_text(),
                        output, record)
            need([r["group"] for r in rows] == ["nvidia"] * 20 + ["backend"] * 20,
                 "all_cases_exact_order")
            need(all(row["passed"] is True for row in rows), "all_fixed_cases_passed")
            result["passed"] = True
        except BaseException as error:
            result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
        finally:
            try:
                result["source_after"] = snapshot(source, freeze)
                need(result["source_after"] == before and
                     identity(freeze_path)["sha256"] == args.freeze_sha256, "source_and_freeze_unchanged")
                result["runtime_after"] = identity(binary, 16 << 20)
                need(result["runtime_after"] == runtime["binary"], "interpreter_unchanged")
                forbidden = sorted(name for name in sys.modules if name.split(".")[0] in
                                   {"torch", "numpy", "transformers", "funasr", "tensorflow", "jax", "keras"})
                need(not forbidden and not calls, "no_framework_or_network_execution")
                result["forbidden_framework_modules"] = forbidden
            except BaseException:
                result["passed"] = False
                result["final_verification_error"] = traceback.format_exc()
    result.update(cases=len(rows), passed_cases=sum(row["passed"] is True for row in rows),
                  forbidden_runtime_attempts=calls, elapsed_wall_ns=time.monotonic_ns() - start_wall,
                  elapsed_cpu_ns=time.process_time_ns() - start_cpu,
                  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    raw_json(output / "RESULT.json", result)
    members = {path.relative_to(output).as_posix(): identity(path, 1 << 20)
               for path in sorted(output.rglob("*")) if path.is_file()}
    raw_json(output / "MANIFEST.json", {"schema": "hepta.omni.pytorch-nvidia.unit-manifest.v1",
                                      "members": members})
    print(json.dumps({"passed": result["passed"], "cases": len(rows)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
