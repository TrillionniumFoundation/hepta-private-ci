"""CPU600 entrypoint: verified private inputs, qualification, then frozen science."""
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
root = Path.cwd()/"integrated_source"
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
entry = root/"tools/hcsn/integrated_operator_20261229_r2"
qualification = Path.cwd()/"QUALIFICATION.json"
run_output = Path.cwd()/"private_science_results"
stdout, stderr = io.StringIO(), io.StringIO()
report = dict(schema="hepta.integrated-hx-theta.cloud.v1",
    snapshot_sha256=hashlib.sha256(snapshot_bytes).hexdigest(),
    source_commit=snapshot["source_commit"], source_sha256={k:v["sha256"] for k,v in snapshot["files"].items()},
    input_attestation_sha256=hashlib.sha256(Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).read_bytes()).hexdigest(),
    scientific_training_started=False, completed=False)
previous_argv, previous_path = sys.argv[:], sys.path[:]
sys.path.insert(0, str(entry))
try:
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        sys.argv = [str(entry/"qualify.py"), "--output", str(qualification)]
        runpy.run_path(str(entry/"qualify.py"), run_name="__main__")
        checked = json.loads(qualification.read_text())
        if checked.get("passed") is not True:
            raise ValueError("qualification failed; no corpus training permitted")
        report["scientific_training_started"] = True
        sys.argv = [str(entry/"run.py"), "--source", str(inputs/"alice.txt"),
                    "--qualification", str(qualification), "--output", str(run_output)]
        runpy.run_path(str(entry/"run.py"), run_name="__main__")
        report["completed"] = json.loads((run_output/"AGGREGATE.json").read_text())["completed"]
except BaseException:
    report["failure"] = traceback.format_exc()
finally:
    sys.argv, sys.path[:] = previous_argv, previous_path
report["stdout"], report["stderr"] = stdout.getvalue(), stderr.getvalue()
if qualification.exists():
    report["qualification"] = json.loads(qualification.read_text())
if (run_output/"AGGREGATE.json").exists():
    report["results"] = json.loads((run_output/"AGGREGATE.json").read_text())
elif (run_output/"AGGREGATE.partial.json").exists():
    report["partial_results"] = json.loads((run_output/"AGGREGATE.partial.json").read_text())
report["source_unchanged_after"] = all(hashlib.sha256((root/k).read_bytes()).hexdigest() == v["sha256"]
                                         for k, v in snapshot["files"].items())
report["elapsed_seconds"] = time.perf_counter()-started
report["completed"] = bool(report["completed"] and report["source_unchanged_after"])
private_archive = Path.cwd()/"PRIVATE_RESULTS.zip"
with zipfile.ZipFile(private_archive, "x", compression=zipfile.ZIP_DEFLATED) as archive:
    if qualification.exists():
        archive.write(qualification, "QUALIFICATION.json")
    if run_output.exists():
        for path in sorted(run_output.iterdir()):
            if path.is_file():
                archive.write(path, "private_science_results/"+path.name)
report["private_archive"] = dict(bytes=private_archive.stat().st_size,
    sha256=hashlib.sha256(private_archive.read_bytes()).hexdigest(),
    publication="Keep private; contains checkpoints and sampled raw text. Public report contains hashes/metrics only.")
Path("RESULTS.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n", encoding="utf-8")
print(json.dumps({key:report[key] for key in ("completed", "scientific_training_started",
    "source_unchanged_after", "elapsed_seconds")}), flush=True)
if not report["completed"]:
    raise SystemExit(1)
