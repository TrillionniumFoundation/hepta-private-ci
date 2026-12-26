"""Fixed pure mapping checks; no real environment values or native/SMT calls."""
import argparse
from collections.abc import Mapping
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
CASES = (
    "job_only", "unrelated_values_unread", "same_before_after", "separate_capture_current",
    "missing_job", "engine_scratch", "other_hepta", "empty_id", "non_string_id",
    "uppercase_id", "oversized_component", "wrong_component_count", "changed_job",
    "removed_after", "forbidden_added_after", "retained_field_forged")
JOB_A = "1a2b04790ad-d253-2b811"
JOB_B = "1a2b04790ae-d253-2b812"

class NamesOnly(Mapping):
    def __init__(self, values):
        self.values = dict(values)
        self.original = dict(values)
        self.reads = []
    def __iter__(self):
        return iter(self.values)
    def __len__(self):
        return len(self.values)
    def __getitem__(self, key):
        self.reads.append(key)
        if key != "HEPTA_RUNTIME_JOB_ID":
            raise AssertionError("a non-job environment value was accessed")
        return self.values[key]

def source_identity(expected):
    raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("mapping source manifest differs")
    value = json.loads(raw)
    for name, item in value["files"].items():
        p = HERE / name
        if p.is_symlink() or not p.resolve().is_relative_to(HERE):
            raise ValueError("unsafe mapping source member")
        data = p.read_bytes()
        if len(data) != item["bytes"] or sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("mapping source member differs")

def perform(name, observe_job, require_same_job):
    key = "HEPTA_RUNTIME_JOB_ID"
    spies = []
    def read(values):
        spy = NamesOnly(values)
        spies.append(spy)
        return observe_job(spy)
    returned, error = None, None
    try:
        if name == "job_only":
            returned = read({key: JOB_A})
        elif name == "unrelated_values_unread":
            returned = read({key: JOB_A, "PATH": object(), "OMP_NUM_THREADS": object()})
        elif name == "same_before_after":
            returned = require_same_job(read({key: JOB_A}), read({key: JOB_A}))
        elif name == "separate_capture_current":
            captured, current = read({key: JOB_A}), read({key: JOB_B})
            require_same_job(captured, captured)
            require_same_job(current, current)
            returned = {"capture": captured, "current": current,
                        "different_job_ids": captured["job_id"] != current["job_id"]}
        elif name == "missing_job":
            returned = read({"PATH": object()})
        elif name == "engine_scratch":
            returned = read({key: JOB_A, "HEPTA_RUNTIME_ENGINE_SCRATCH": object()})
        elif name == "other_hepta":
            returned = read({key: JOB_A, "HEPTA_PROFILE": object()})
        elif name == "empty_id":
            returned = read({key: ""})
        elif name == "non_string_id":
            returned = read({key: 7})
        elif name == "uppercase_id":
            returned = read({key: "1A-d253-2b811"})
        elif name == "oversized_component":
            returned = read({key: "a" * 33 + "-1-1"})
        elif name == "wrong_component_count":
            returned = read({key: "1-2"})
        elif name == "changed_job":
            returned = require_same_job(read({key: JOB_A}), read({key: JOB_B}))
        elif name == "removed_after":
            returned = require_same_job(read({key: JOB_A}), read({"PATH": object()}))
        elif name == "forbidden_added_after":
            returned = require_same_job(read({key: JOB_A}),
                                        read({key: JOB_A, "HEPTA_PROFILE": object()}))
        elif name == "retained_field_forged":
            before = read({key: JOB_A})
            forged = {**before, "admitted_hepta_names": []}
            returned = require_same_job(before, forged)
        else:
            raise AssertionError("unplanned case")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    return {"name": name, "returned": returned, "error": error,
            "value_reads": [key for spy in spies for key in spy.reads],
            "mapping_unchanged": all(spy.values == spy.original for spy in spies)}

def run(args):
    source_identity(args.source_manifest)
    sys.path.insert(0, str(HERE))
    from retention import json_write, manifest, failure
    from runtime_job_identity import observe_job, require_same_job
    root = Path(args.output)
    root.mkdir(exist_ok=False)
    started = time.monotonic()
    caught, errors, results = None, [], []
    try:
        json_write(root / "ADMISSION.json", {
            "source_manifest_sha256": args.source_manifest, "role": "pure_mapping",
            "cases": list(CASES), "real_environment_values_read": False,
            "imports_hepta_z3_or_model": False, "processes_started": 0,
            "environment_mutations": 0})
        for index, name in enumerate(CASES):
            json_write(root / ("%02d.before.json" % index), {"name": name, "index": index})
            row = perform(name, observe_job, require_same_job)
            json_write(root / ("%02d.returned.json" % index), row)
            results.append(row)
            expected_success = index < 4
            if expected_success != (row["error"] is None):
                raise AssertionError("unexpected mapping outcome")
            if row["error"] is not None and row["error"]["type"] not in ("TypeError", "ValueError"):
                raise AssertionError("mapping failed through an unintended path")
            if not row["mapping_unchanged"] or any(k != "HEPTA_RUNTIME_JOB_ID" for k in row["value_reads"]):
                raise AssertionError("environment mapping preservation differs")
            if name == "separate_capture_current" and not row["returned"]["different_job_ids"]:
                raise AssertionError("historical capture was confused with the current job")
        reads = sum(len(row["value_reads"]) for row in results)
        if reads != 16:
            raise AssertionError("fixed approved-value access count differs")
        json_write(root / "RESULT.json", {
            "passed": True, "source_manifest_sha256": args.source_manifest,
            "role": "pure_mapping", "cases": 16, "accepted": 4, "refused": 12,
            "approved_job_value_reads": reads, "real_environment_values_read": False,
            "model_calls": 0, "solver_checks": 0, "native_calls": 0,
            "processes_started": 0, "environment_mutations": 0,
            "wall_seconds": time.monotonic() - started})
    except BaseException as exc:
        caught = failure(exc)
        try:
            json_write(root / "FAILURE.json", caught)
        except BaseException as secondary:
            errors.append({"phase": "failure_write", **failure(secondary)})
    finally:
        for label, action in (
            ("process", lambda: json_write(root / "PROCESS.json", {
                "status": "PASSED" if caught is None and not errors else "FAILED",
                "error": caught, "finalization_errors": list(errors),
                "completed_case_count": len(results)})),
            ("manifest", lambda: json_write(root / "FILE_MANIFEST.json", manifest(root, errors)))):
            try:
                action()
            except BaseException as exc:
                errors.append({"phase": label, **failure(exc)})
                print(json.dumps(errors[-1]), file=sys.stderr, flush=True)
    return 0 if caught is None and not errors else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--output", required=True)
    raise SystemExit(run(parser.parse_args()))
