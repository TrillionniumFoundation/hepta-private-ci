"""Fresh child entry: source admission precedes all candidate imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

ENTERED, CPU_ENTERED = time.monotonic(), time.process_time()
parser = argparse.ArgumentParser()
parser.add_argument("--request", required=True)
args = parser.parse_args()
request = json.loads(Path(args.request).read_bytes())
source, output = Path(__file__).resolve().parent, Path(request["science_output"])
raw_manifest = (source / "SOURCE_MANIFEST.json").read_bytes()
if hashlib.sha256(raw_manifest).hexdigest() != request["source_manifest_sha256"]:
    raise SystemExit("Source manifest differs before imports")
for name, item in json.loads(raw_manifest)["files"].items():
    path = source / name
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to(source):
        raise SystemExit("Unsafe source member")
    raw = path.read_bytes()
    if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise SystemExit("Source bytes differ before imports")
sys.path.insert(0, str(source))
from sp_io import encode, manifest, write
from sp_contract import AS_LIMIT, FILE_LIMIT, NOFILE, ROLE_LIMITS
from sp_environment import identity as environment_identity
from sp_journal import Journal
from sp_admission import load_saved_inputs
from sp_inputs import admit_baseline, admit_snapshot
from sp_qualify import qualify

role = request["role"]
profile = ROLE_LIMITS[role]
output.mkdir(exist_ok=False)
captured_job = os.environ.get("HEPTA_RUNTIME_JOB_ID")
errors, failure, result, journal = [], None, None, None
identity = {key: request[key] for key in ("role", "source_manifest_sha256", "executor_manifest_sha256", "commit")}
def retain(name, value):
    write(output / name, encode(value))
def attempt(name, operation):
    try:
        return operation()
    except BaseException as error:
        errors.append({"phase": name, "error": repr(error)})
        try:
            os.write(2, (name + ": " + repr(error) + "\n").encode())
        except BaseException:
            pass
try:
    limits = {resource.RLIMIT_CPU: tuple(profile["cpu"]),
              resource.RLIMIT_AS: (AS_LIMIT, AS_LIMIT), resource.RLIMIT_FSIZE: (FILE_LIMIT, FILE_LIMIT),
              resource.RLIMIT_NOFILE: (NOFILE, NOFILE)}
    for key, value in limits.items():
        resource.setrlimit(key, value)
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {min(allowed)})
    environment = environment_identity()
    if {k: v for k, v in environment.items() if k != "runtime_job"} != request["numerical_environment"]:
        raise ValueError("Child numerical environment differs from the admitted outer environment")
    admission = dict(identity, runtime_job=captured_job, environment=environment,
        requested_limits={str(k): list(v) for k, v in limits.items()},
        actual_limits={str(k): list(resource.getrlimit(k)) for k in limits},
        affinity=sorted(os.sched_getaffinity(0)))
    retain("ADMISSION.json", admission)
    if admission["actual_limits"] != admission["requested_limits"]:
        raise ValueError("Requested resource limits did not take effect")
    journal = Journal(output / "journal", admission, profile["raw_bytes"],
                      min(ENTERED + profile["child_seconds"] - 5, request["absolute_work_deadline"]))
    if role == "qualify":
        result = qualify(journal, output)
    else:
        from sp_success import verify_outer
        checked = verify_outer(Path(request["qualification_snapshot"]), "qualify",
            {**identity, "role": "qualify"}, request["qualification_manifest_sha256"])
        old_environment = checked["admission"]["environment"]
        if {k: v for k, v in old_environment.items() if k != "runtime_job"} != request["numerical_environment"]:
            raise ValueError("Qualification and diagnosis environments differ")
        binding = json.loads((source / "INPUT_BINDING.json").read_bytes())
        raw_snapshots, raw_baseline = load_saved_inputs(Path(request["input_snapshot"]), binding)
        snapshots = [admit_snapshot(value, label) for label, value in zip(("initial", "final"), raw_snapshots)]
        baseline = admit_baseline(raw_baseline)
        journal.event("saved_input_admitted", {"source_members": binding["selected_members"],
            "parameter_ids": [x["parameter_id"] for x in snapshots], "baseline": baseline})
        from sp_study import diagnose
        result = diagnose(snapshots, baseline, journal)
    result.update(identity)
    retain("RESULT.json", result)
    journal.event("role_passed", {"role": role, "passed": True})
except BaseException as error:
    failure = {"error": repr(error), "traceback": traceback.format_exc()}
    attempt("failure_retention", lambda: retain("FAILURE.json", failure))
finally:
    if os.environ.get("HEPTA_RUNTIME_JOB_ID") != captured_job:
        errors.append({"phase": "owner", "error": "Normal runtime job identity changed"})
    if journal is not None:
        returned_errors = attempt("journal_close", lambda: journal.close(
            "PASSED" if result is not None and failure is None and not errors else "FAILED"))
        if returned_errors:
            errors.extend({"phase": "journal_close", "error": x} for x in returned_errors)
    process = dict(identity, status="PASSED" if result is not None and failure is None and not errors else "FAILED",
        error=failure, finalization_errors=list(errors), captured_runtime_job=captured_job,
        current_runtime_job=os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        wall_seconds=time.monotonic() - ENTERED, process_cpu_seconds=time.process_time() - CPU_ENTERED,
        rusage=list(resource.getrusage(resource.RUSAGE_SELF)))
    attempt("process_retention", lambda: retain("PROCESS.json", process))
    attempt("manifest_retention", lambda: retain("FILE_MANIFEST.json",
        {"files": manifest(output), "finalization_errors": list(errors)}))
raise SystemExit(0 if result is not None and failure is None and not errors else 1)
