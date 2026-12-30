"""CPU600 source-bound continuation; old and new gates precede real fitting."""
import contextlib
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import time
import traceback
import zipfile

sys.dont_write_bytecode = True
assert not sys.flags.optimize, "qualification checks must remain active"
started = time.perf_counter()
inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
snapshot_bytes = gzip.decompress((inputs/"source_bundle.json.gz").read_bytes())
snapshot = json.loads(snapshot_bytes)
root = Path.cwd()/"probability_source"
root.mkdir(exist_ok=False)
for relative, row in snapshot["files"].items():
    destination = root/relative
    if not destination.resolve().is_relative_to(root.resolve()):
        raise ValueError("invalid snapshot path")
    raw = row["content"].encode()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("source identity mismatch: "+relative)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(raw)
legacy_entry = root/"tools/hcsn/integrated_operator_20261229_r2"
entry = legacy_entry/"probability_revision"
qualification = Path.cwd()/"QUALIFICATION.json"
legacy_qualification = Path.cwd()/"LEGACY_QUALIFICATION_CURRENT.json"
run_output = Path.cwd()/"private_probability_results"
stdout, stderr = io.StringIO(), io.StringIO()
report = dict(schema="hepta.hx-theta-probability-readout.cloud.v1",
    snapshot_sha256=hashlib.sha256(snapshot_bytes).hexdigest(),
    source_commit=snapshot["source_commit"], source_sha256={k:v["sha256"] for k,v in snapshot["files"].items()},
    input_attestation_sha256=hashlib.sha256(Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).read_bytes()).hexdigest(),
    scientific_training_started=False, completed=False)
previous_argv, previous_path = sys.argv[:], sys.path[:]
sys.path.insert(0, str(legacy_entry))
try:
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        sys.argv = [str(legacy_entry/"qualify.py"), "--output", str(legacy_qualification)]
        runpy.run_path(str(legacy_entry/"qualify.py"), run_name="__main__")
        if json.loads(legacy_qualification.read_text()).get("passed") is not True:
            raise ValueError("unchanged legacy source fails original gates in this runtime")
        sys.path.insert(0, str(entry))
        sys.argv = [str(entry/"qualify.py"), "--output", str(qualification)]
        runpy.run_path(str(entry/"qualify.py"), run_name="__main__")
        if json.loads(qualification.read_text()).get("passed") is not True:
            raise ValueError("new mathematical qualification failed; no corpus fitting allowed")
        report["scientific_training_started"] = True
        sys.argv = [str(entry/"experiment.py"), "--archive", str(inputs/"legacy_private.zip"),
            "--legacy-results", str(inputs/"legacy_results.json"), "--alice", str(inputs/"alice.txt"),
            "--qualification", str(qualification), "--output", str(run_output)]
        if (inputs/"oz.txt").exists():
            sys.argv += ["--external", str(inputs/"oz.txt"),
                         "--external-manifest", str(inputs/"EXTERNAL_SOURCE.json")]
        runpy.run_path(str(entry/"experiment.py"), run_name="__main__")
        report["completed"] = json.loads((run_output/"AGGREGATE.json").read_text())["completed"]
except BaseException:
    report["failure"] = traceback.format_exc()
finally:
    sys.argv, sys.path[:] = previous_argv, previous_path
report["stdout"], report["stderr"] = stdout.getvalue(), stderr.getvalue()
for path, name in ((qualification, "qualification"), (legacy_qualification, "legacy_qualification_current")):
    if path.exists():
        report[name] = json.loads(path.read_text())
if (run_output/"AGGREGATE.json").exists():
    report["results"] = json.loads((run_output/"AGGREGATE.json").read_text())
elif (run_output/"AGGREGATE.partial.json").exists():
    report["partial_results"] = json.loads((run_output/"AGGREGATE.partial.json").read_text())
report["source_unchanged_after"] = all(hashlib.sha256((root/k).read_bytes()).hexdigest() == v["sha256"]
                                         for k, v in snapshot["files"].items())
report["elapsed_seconds"] = time.perf_counter()-started
report["completed"] = bool(report["completed"] and report["source_unchanged_after"])
archive_path = Path.cwd()/"PRIVATE_RESULTS.zip"
with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
    for path in (qualification, legacy_qualification):
        if path.exists():
            archive.write(path, path.name)
    if run_output.exists():
        for path in sorted(run_output.iterdir()):
            if path.is_file():
                archive.write(path, "private_probability_results/"+path.name)
report["private_archive"] = dict(bytes=archive_path.stat().st_size,
    sha256=hashlib.sha256(archive_path.read_bytes()).hexdigest(),
    publication="Keep private; contains fitted fields. Publish source, identities and aggregate measurements.")
Path("RESULTS.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
print(json.dumps({key:report[key] for key in ("completed", "scientific_training_started",
    "source_unchanged_after", "elapsed_seconds")}), flush=True)
if not report["completed"]:
    raise SystemExit(1)
