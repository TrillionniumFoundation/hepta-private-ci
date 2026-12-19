"""Frozen stdlib final-publication fixtures; never import the natural runner."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import platform
import sys
import traceback
import types

SOURCE_BLOB = "cd8c8fd0e6c9705c3bda62476b7cb953a37ecd40"
ADMISSION_SOURCE_BLOB = "d65f4da0313e9fc0fdf241923ed7e4c2cc5001d4"
ADMISSION_CASES = (
    ("admission_within_deadline", None, None, 100.0, True, 1),
    ("admission_exact_deadline", None, None, 120.0, True, 1),
    ("admission_late_descriptor", "descriptor:admission.json", None, 100.0, False, 2),
    ("admission_permanent_write_error", None, "always_admission", 100.0, False, 2),
)
CASES = (
    ("within_deadline", None, None, True, 100.0, True, 1),
    ("exact_deadline", None, None, True, 300.0, True, 1),
    ("late_result_write", "save:result.json", None, True, 100.0, False, 2),
    ("late_manifest_write", "save:artifact-manifest.json", None, True, 100.0, False, 2),
    ("late_final_descriptor", "descriptor:artifact-manifest.json", None, True, 100.0, False, 2),
    ("prior_science_failure", None, None, False, 100.0, False, 1),
    ("one_manifest_write_error", None, "once_manifest", True, 100.0, False, 2),
    ("permanent_result_write_error", None, "always_result", True, 100.0, False, 2),
)


def check(value, message):
    if not value:
        raise AssertionError(message)


def raw_identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def identity(path):
    return raw_identity(path.read_bytes())


class FixtureIO:
    def __init__(self, late, failure, now, limit=300):
        self.late, self.failure, self.now = late, failure, now
        self.limit = limit
        self.events, self.failures = [], 0
        self.SCIENCE_SECONDS = 300

    def event(self, name):
        self.events.append(name)
        if name == self.late:
            self.now = self.limit + 0.25

    def save(self, path, value):
        name = "save:" + path.name
        should_fail = ((self.failure == "once_manifest" and path.name == "artifact-manifest.json"
                        and self.failures == 0)
                       or (self.failure == "always_result" and path.name == "result.json")
                       or (self.failure == "always_admission" and path.name == "admission.json"))
        if should_fail:
            self.events.append("failure:" + name)
            self.failures += 1
            raise OSError("predeclared publication fault")
        path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
        self.event(name)

    def descriptor(self, path):
        raw = path.read_bytes()
        result = {"path": str(path.resolve()), "bytes": len(raw),
                  "sha256": hashlib.sha256(raw).hexdigest()}
        self.event("descriptor:" + path.name)
        return result

    def perf_counter(self):
        self.events.append("clock")
        return self.now


def run_case(node, output, case):
    name, late, failure, initial_complete, clock, expected_complete, attempts = case
    directory = output / name
    directory.mkdir()
    payload = directory / "retained_partial.bin"
    payload.write_bytes(b"fixed engineering fixture; not a scientific NPZ\n")
    before = identity(payload)
    io = FixtureIO(late, failure, clock)
    namespace = {"C": io, "time": io, "traceback": traceback}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<pinned-finalization-only>", "exec"), namespace)
    report = {"schema": "hepta.final-publication.fixture", "complete": initial_complete,
              "rows": [{} for _ in range(36)], "elapsed_seconds": 50.0,
              "failures": [] if initial_complete else ["predeclared original science failure"]}
    result = namespace["finalize_publication"](directory, report, 0.0)
    check(result["complete"] is expected_complete, name + ": completion")
    check(result["required_exit_code"] == (0 if expected_complete else 4), name + ": exit")
    check(result["final_publication_attempts"] == attempts, name + ": bounded attempts")
    check(identity(payload) == before, name + ": original partial bytes changed")
    check(result["source_deadline_met"] is (io.now <= 300), name + ": deadline flag")
    check(result["final_publication_observed_seconds"] == io.now, name + ": final observed time")
    check(result["final_stdout_covered_by_outer_supervisor"] is True, name + ": stdout scope")
    check(io.events[-1] == "clock", name + ": deadline observation is not last operation")
    published = failure != "always_result"
    check(result["publication_complete"] is published, name + ": publication state")
    if published:
        actual_report = json.loads((directory / "result.json").read_text())
        manifest = json.loads((directory / "artifact-manifest.json").read_text())
        check(actual_report["complete"] is expected_complete and manifest["complete"] is expected_complete,
              name + ": raw files disagree with final result")
        check(actual_report["elapsed_seconds_scope"] == "before_final_result_manifest_publication",
              name + ": old elapsed field overclaims")
        entries = {row["path"]: row for row in manifest["files"]}
        check(set(entries) == {"result.json", "retained_partial.bin"}, name + ": manifest self-reference")
        for file_name, row in entries.items():
            raw = (directory / file_name).read_bytes()
            check(row["bytes"] == len(raw) and row["sha256"] == hashlib.sha256(raw).hexdigest(),
                  name + ": manifest identity")
        for key, file_name in (("result", "result.json"), ("manifest", "artifact-manifest.json")):
            raw = (directory / file_name).read_bytes()
            check(result[key]["bytes"] == len(raw) and result[key]["sha256"] == hashlib.sha256(raw).hexdigest(),
                  name + ": final descriptor identity")
        check(io.events[-2] == "descriptor:artifact-manifest.json",
              name + ": final descriptor omitted before clock")
    else:
        check(result["result"] is None and result["manifest"] is None,
              name + ": failed publication claimed descriptors")
        check(io.failures == 2 and not (directory / "result.json").exists(),
              name + ": permanent write failure was retried beyond the bound")
    if late or failure:
        check(bool(result["errors"]), name + ": failure was dropped")
    return {"name": name, "passed": True, "result": result,
            "events": io.events, "retained_input": before,
            "files": {path.name: identity(path) for path in sorted(directory.iterdir()) if path.is_file()}}


def run_admission_case(node, output, case):
    name, late, failure, clock, expected_complete, attempts = case
    directory = output / name
    directory.mkdir()
    path = directory / "admission.json"
    io = FixtureIO(late, failure, clock, limit=120)
    namespace = {"C": io, "time": io, "traceback": traceback}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<pinned-admission-only>", "exec"), namespace)
    report = {"schema": "hepta.admission-publication.fixture", "complete": True,
              "quality_output_observed": False, "elapsed_seconds": 50.0, "errors": []}
    result = namespace["finalize_admission"](path, report, 0.0)
    check(result["complete"] is expected_complete, name + ": completion")
    check(result["required_exit_code"] == (0 if expected_complete else 4), name + ": exit")
    check(result["final_publication_attempts"] == attempts, name + ": bounded attempts")
    check(result["admission_deadline_met"] is (io.now <= 120), name + ": deadline")
    check(result["final_publication_observed_seconds"] == io.now, name + ": final observation")
    check(io.events[-1] == "clock", name + ": final observation order")
    published = failure != "always_admission"
    check(result["publication_complete"] is published, name + ": publication state")
    if published:
        actual = json.loads(path.read_text())
        check(actual["complete"] is expected_complete and actual["quality_output_observed"] is False,
              name + ": admission raw state")
        check(actual["elapsed_seconds_scope"] == "before_final_admission_publication",
              name + ": elapsed scope")
        raw = path.read_bytes()
        check(result["admission"]["bytes"] == len(raw)
              and result["admission"]["sha256"] == hashlib.sha256(raw).hexdigest(), name + ": descriptor")
        check(io.events[-2] == "descriptor:admission.json", name + ": late descriptor omission")
    else:
        check(result["admission"] is None and io.failures == 2 and not path.exists(),
              name + ": permanent failure claim")
    if late or failure:
        check(bool(result["errors"]), name + ": lost failure")
    return {"name": name, "passed": True, "result": result, "events": io.events,
            "files": {path.name: identity(path)} if path.exists() else {}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--admission-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Use a new create-only engineering output directory")
    args.output.mkdir(parents=True)
    report = {"schema": "hepta.natural-finalization-engineering.v1", "status": "running",
              "python": platform.python_version(), "optimization": sys.flags.optimize,
              "expected_cases": len(CASES) + len(ADMISSION_CASES), "cases": [],
              "expected_natural_cases": len(CASES), "expected_admission_cases": len(ADMISSION_CASES),
              "source_expected_git_blob": SOURCE_BLOB, "admission_expected_git_blob": ADMISSION_SOURCE_BLOB,
              "torch_imported": False, "natural_runner_imported": False,
              "model_calls": 0, "scientific_runs": 0, "random_draws": 0}

    def save():
        (args.output / "verification.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n")

    try:
        check(sys.flags.optimize == 0, "Optimization must remain disabled")
        source_raw = args.source.read_bytes()
        admission_raw = args.admission_source.read_bytes()
        report["source_before"] = raw_identity(source_raw)
        report["verifier"] = identity(Path(__file__))
        report["admission_source_before"] = raw_identity(admission_raw)
        check(report["admission_source_before"]["git_blob"] == ADMISSION_SOURCE_BLOB,
              "Exact admission source Git identity")
        check(report["source_before"]["git_blob"] == SOURCE_BLOB, "Exact source Git identity")
        tree = ast.parse(source_raw)
        matches = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                   and node.name == "finalize_publication"]
        check(len(matches) == 1, "Unique finalization definition")
        node = matches[0]
        check(not any(isinstance(x, (ast.Import, ast.ImportFrom)) for x in ast.walk(node)),
              "No imports inside extracted helper")
        check(not any(isinstance(x, ast.Name) and x.id in ("torch", "np") for x in ast.walk(node)),
              "No neural or NumPy reference inside helper")
        admission_tree = ast.parse(admission_raw)
        admission_matches = [n for n in admission_tree.body if isinstance(n, ast.FunctionDef)
                             and n.name == "finalize_admission"]
        check(len(admission_matches) == 1, "Unique admission definition")
        admission_node = admission_matches[0]
        check(not any(isinstance(n, (ast.Import, ast.ImportFrom))
                      or (isinstance(n, ast.Name) and n.id in ("torch", "np"))
                      for n in ast.walk(admission_node)), "No imports or neural references in admission helper")
        save()
        for case in CASES:
            report["current_case"] = case[0]
            save()
            report["cases"].append(run_case(node, args.output, case))
            save()
        for case in ADMISSION_CASES:
            report["current_case"] = case[0]
            save()
            report["cases"].append(run_admission_case(admission_node, args.output, case))
            save()
        check(len(report["cases"]) == len(CASES) + len(ADMISSION_CASES), "Complete fixed cohort")
        report["status"] = "passed"
    except Exception:
        report.update(status="failed", error=traceback.format_exc())
    finally:
        try:
            report["source_after"] = identity(args.source)
            check(report.get("source_before") == report["source_after"], "Source changed")
            report["admission_source_after"] = identity(args.admission_source)
            check(report.get("admission_source_before") == report["admission_source_after"],
                  "Admission source changed")
        except Exception:
            report.update(status="failed", identity_error=traceback.format_exc())
        save()
    print(json.dumps({"status": report["status"], "cases": len(report["cases"]),
                      "model_calls": 0, "scientific_runs": 0}), flush=True)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
