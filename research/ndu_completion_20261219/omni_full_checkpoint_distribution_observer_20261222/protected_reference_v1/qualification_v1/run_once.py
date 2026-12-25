"""One bounded local qualification. No network, provider filesystem or library load."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

START, CPU = time.monotonic(), time.process_time()
DEADLINE = START + 45
MAX_OUTPUT = 2 << 20


def need(ok, code):
    if not ok:
        raise ValueError(code)


def identity(path, cap=32 << 20):
    need(time.monotonic() < DEADLINE, "qualification_identity_deadline")
    before = path.lstat()
    need(path.is_file() and not path.is_symlink() and before.st_nlink == 1 and before.st_size <= cap,
         "qualification_regular_bound")
    data = path.read_bytes()
    after = path.lstat()
    keys = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(tuple(getattr(before, k) for k in keys) == tuple(getattr(after, k) for k in keys),
         "qualification_identity_changed")
    need(time.monotonic() < DEADLINE, "qualification_identity_return_deadline")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}, data


def main():
    need(len(sys.argv) == 3, "qualification_fixed_arguments")
    freeze_path, output = Path(sys.argv[1]), Path(sys.argv[2])
    need(freeze_path.is_absolute() and output.is_absolute(), "qualification_absolute_paths")
    output.mkdir(mode=0o700, exist_ok=False)
    records, new_records, source_before, source_after = [], [], {}, {}
    failure, secondary, summary, new_summary, proof = None, [], None, None, None
    input_bytes = {}
    output_bytes, artifacts = 0, []

    def put(name, value):
        nonlocal output_bytes
        data = (json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode()
        need(output_bytes + len(data) <= MAX_OUTPUT, "qualification_output_bound")
        output_bytes += len(data)
        path = output / name
        with path.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        artifacts.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})

    freeze, pins = None, []
    try:
        freeze_identity, raw = identity(freeze_path, 1 << 20)
        freeze = json.loads(raw)
        need(freeze["schema"] == "hepta.omni.cuda-protected-reference.qualification-freeze.v1" and
             freeze["source_publication"] and freeze["fixture_acquisition_verified"] is True,
             "published_complete_qualification_freeze")
        need(freeze["output_root"] == str(output), "fixed_qualification_output")
        runtime, files = freeze["runtime"], freeze["files"]
        need(runtime is not None and tuple(sys.version_info[:3]) == tuple(runtime["version"]) and
             sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
             not sys.flags.optimize, "fixed_python_flags_and_version")
        need(str(Path(sys.executable).resolve(strict=True)) == runtime["executable"]["path"],
             "fixed_qualification_interpreter")
        roles = {row["role"]: row for row in files}
        expected = {"run_once", "fixture_fs", "fixture_bytes", "qualification_cases", "case_plan",
                    "fixture_reference", "fixture_records", "qualification_protected", "new_case_plan",
                    "helper", "loaded_closure", "official_wheels", "wheel", "official_receipt"}
        need(len(files) == 14 and set(roles) == expected, "exact_fourteen_input_roles")
        own = Path(__file__).resolve().parent
        for role in ("run_once", "fixture_fs", "fixture_bytes", "qualification_cases",
                     "fixture_reference", "fixture_records", "qualification_protected"):
            need(roles[role]["path"] == str(own / (role + ".py")), "fixed_checker_module_path")
        pins = files + [runtime["executable"]] + runtime["files"]
        need(len(pins) <= 512 and len({row["path"] for row in pins}) == len(pins), "finite_unique_input_closure")
        for row in pins:
            actual, raw_input = identity(Path(row["path"]))
            need(actual == {k: row[k] for k in ("bytes", "sha256")}, "qualification_input_pin")
            source_before[row["path"]] = actual
            if row in files:
                input_bytes[row["role"]] = raw_input
        sys.path.insert(0, str(own))
        import fixture_bytes
        import fixture_fs
        import qualification_cases
        import fixture_reference
        import fixture_records
        import qualification_protected
        for module in (fixture_bytes, fixture_fs, qualification_cases, fixture_reference,
                       fixture_records, qualification_protected):
            need(Path(module.__file__).resolve().parent == own, "fixed_qualification_modules")
        body, official, proof = fixture_bytes.load_fixture(
            Path(roles["wheel"]["path"]), Path(roles["official_receipt"]["path"]), DEADLINE)
        put("OFFICIAL_REFERENCE.json", proof)
        spec = importlib.util.spec_from_file_location("qualified_provider_cuda_copy", roles["helper"]["path"])
        helper = importlib.util.module_from_spec(spec)
        exec(compile(input_bytes["helper"], roles["helper"]["path"], "exec"), helper.__dict__)
        plan = json.loads(input_bytes["case_plan"])
        closure_text = input_bytes["loaded_closure"].decode("utf-8")
        summary = qualification_cases.run_all(helper, body, official, proof, closure_text, plan, DEADLINE, records)
        need(summary["cases"] == 78 and summary["checks"] == 318 and summary["accepted"] == 5 and
             summary["rejected"] == 73 and summary["all_checks_true"], "qualification_fixed_results")
        new_summary = qualification_protected.run_all(helper, input_bytes["wheel"], body, official,
            closure_text, input_bytes["official_wheels"].decode("utf-8"),
            json.loads(input_bytes["new_case_plan"]), DEADLINE, new_records)
        need(new_summary["cases"] == 30 and new_summary["checks"] == 180 and
             new_summary["accepted"] == 2 and new_summary["rejected"] == 28 and
             new_summary["all_checks_true"], "qualification_protected_results")
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        try:
            for row in pins:
                actual, _ = identity(Path(row["path"]))
                source_after[row["path"]] = actual
                need(actual == {k: row[k] for k in ("bytes", "sha256")}, "qualification_input_after_pin")
            if freeze is not None:
                need(identity(freeze_path, 1 << 20)[0] == freeze_identity, "qualification_freeze_changed")
        except BaseException as error:
            item = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
            if failure is None:
                failure = item
            else:
                secondary.append(item)
    report = {"schema": "hepta.omni.cuda-protected-reference.qualification-result.v1", "passed": failure is None,
        "failure": failure, "secondary_failures": secondary, "summary": summary, "cases": records,
        "protected_summary": new_summary, "protected_cases": new_records,
        "not_run": 108 - len(records) - len(new_records), "inputs_before": source_before, "inputs_after": source_after,
        "official_reference": proof, "provider_copy_actual_identity": None,
        "provider_copy_actual_passed": False, "model_calls": 0, "cloud_actions": 0,
        "source_files_modified": 0, "elapsed_before_result": time.monotonic() - START,
        "CPU_before_result": time.process_time() - CPU, "output_cap": MAX_OUTPUT,
        "actual_protected_directory_admitted": False, "actual_provider_directory_admitted": False,
        "scope": "78 compatible cases plus 30 protected-reference cases; fixed wheel bytes, synthetic FS/transport; original owner entry"}
    try:
        put("RESULT.json", report)
        put("MANIFEST.json", {"files": list(artifacts), "source_first_failure_preserved": True})
        print(json.dumps({"passed": report["passed"], "cases": len(records) + len(new_records),
              "checks": sum(len(x["checks"]) for x in records + new_records)}, sort_keys=True), flush=True)
        need(time.monotonic() < DEADLINE, "qualification_post_report_deadline")
    except BaseException:
        traceback.print_exc()
        return 1
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
