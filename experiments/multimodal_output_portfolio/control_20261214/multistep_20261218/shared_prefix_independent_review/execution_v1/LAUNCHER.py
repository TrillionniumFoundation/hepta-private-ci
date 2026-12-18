"""Run the frozen independent result reader once; no model or producer imports."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

started = time.perf_counter()
task = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-prefix-independent-review-268a92e-81f0-v1")
asset = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
archive = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-shared-prefix-science-764dce2d-root-20261218-v2/ORIGINAL_RESULTS.zip")
admission_path = asset / "admission_prepared_v3/admission.json"
admission_bytes = admission_path.read_bytes()
if hashlib.sha256(admission_bytes).hexdigest() != "7065e79927b01ec4b8a769d8d17152fdcdf314fd09d9c4415c2fd1ab92052371":
    raise ValueError("Original admission identity differs")
original = Path(json.loads(admission_bytes)["scientific_output"])
if original != asset / "science" or Path(sys.prefix).resolve() != (asset / "venv").resolve():
    raise ValueError("Exact original input and Python environment required")
payload = json.loads(sys.stdin.read(131073))
expected = {"audit_prefix.py": "b8f80dd40f7aa84c38924a3e5764203c129f4769",
            "INPUTS.json": "45d98e99fe1eedea7f3591c6f6da469b1b96bd0a"}
if set(payload) != set(expected):
    raise ValueError("Exact reader source payload set required")
verified = {}
for name, oid in expected.items():
    raw = payload[name].encode()
    actual = hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest()
    if actual != oid:
        raise ValueError("Frozen Git blob differs: " + name)
    verified[name] = {"git_blob": actual, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
ast.parse(payload["audit_prefix.py"], filename="audit_prefix.py")
task.mkdir(exist_ok=False)
for name, text in payload.items():
    with (task / name).open("x") as handle:
        handle.write(text)
binding = {"schema": "ndu-prefix-independent-reader-execution-v1",
           "source_commit": "268a92e5c813ddc6373c7cbcd5ebf8653a5e124e",
           "verified_sources": verified, "admission_sha256": hashlib.sha256(admission_bytes).hexdigest(),
           "archive": str(archive), "original": str(original), "prefix": sys.prefix,
           "requested_wall_seconds": 60, "child_timeout_seconds": 50,
           "requested_memory_max_bytes": 1073741824, "requested_cpu_quota_percent": 100,
           "scientific_source_executed": False, "new_model_execution": False}
with (task / "SOURCE_BINDING.json").open("x") as handle:
    handle.write(json.dumps(binding, indent=2) + "\n")
command = [sys.executable, "-I", "-B", str(task / "audit_prefix.py"),
           "--pins", str(task / "INPUTS.json"), "--archive", str(archive),
           "--original", str(original), "--output", str(task / "results")]
timed_out = False
with (task / "STDOUT.raw.txt").open("xb") as out, (task / "STDERR.raw.txt").open("xb") as err:
    try:
        child = subprocess.run(command, stdout=out, stderr=err, timeout=50, check=False)
        code = child.returncode
    except subprocess.TimeoutExpired:
        code, timed_out = 124, True
result_path = task / "results/RESULT.json"
end = {"schema": "ndu-prefix-independent-reader-end-v1", "returncode": code, "timed_out": timed_out,
       "wall_seconds_full_wrapper": time.perf_counter() - started,
       "self_cpu_seconds": time.process_time(),
       "child_cpu_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
       "child_peak_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024,
       "result_exists": result_path.is_file(),
       "result_sha256": hashlib.sha256(result_path.read_bytes()).hexdigest() if result_path.is_file() else None,
       "stdout_bytes": (task / "STDOUT.raw.txt").stat().st_size,
       "stderr_bytes": (task / "STDERR.raw.txt").stat().st_size}
with (task / "END.json").open("x") as handle:
    handle.write(json.dumps(end, indent=2) + "\n")
print(json.dumps(end))
sys.exit(code)
