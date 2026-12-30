"""Run only this frozen successor overlay and preserve every process outcome."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

repo, control_dir, source_commit, output_dir = map(str, sys.argv[1:])
root, control, output = Path(repo), Path(control_dir), Path(output_dir)
output.mkdir(parents=True, exist_ok=False)
identity = json.loads((control / "SOURCE_IDENTITY.json").read_text())
qualification = json.loads((control / "QUALIFICATION_SOURCE_IDENTITY.json").read_text())
for name, digest in qualification["files"].items():
    if hashlib.sha256((control / name).read_bytes()).hexdigest() != digest:
        raise ValueError("qualification source differs: " + name)
def write(name, text):
    (output / name).write_text(text, encoding="utf-8")

entered = {"source_commit": source_commit, "source_identity": identity,
    "qualification_identity": qualification, "python": sys.version, "platform": platform.platform(),
    "supervisor_seconds_per_process": 50, "original_qualification_cases_executed": 0,
    "native_runs": 0, "model_forwards": 0, "original_data_training": 0}
write("ENTERED.json", json.dumps(entered, indent=2, sort_keys=True) + "\n")
execution = {"entered": entered, "processes": []}
with tempfile.TemporaryDirectory(prefix="finite-child-runtime-") as temporary:
    runtime = Path(temporary)
    for section in ("base", "overlay"):
        for row in identity[section]:
            origin = root / identity["base_directory"] if section == "base" else control / "overlay"
            data = (origin / row["path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise ValueError(section + " identity differs: " + row["path"])
            target = runtime / row["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    for name, arguments in (
        ("candidate", [str(control / "capture_controls.py"), str(runtime), str(control / "CONTROLS_INPUT.json"),
            str(control / "SOURCE_IDENTITY.json"), str(output / "CANDIDATE_RECORDS.jsonl"), source_commit]),
        ("reference", [str(control / "verify_controls.py"), str(control / "CONTROLS_INPUT.json"),
            str(output / "CANDIDATE_RECORDS.jsonl")])):
        started = time.perf_counter()
        try:
            process = subprocess.run([sys.executable, *arguments], text=True, capture_output=True, timeout=50)
            record = {"name": name, "exit_code": process.returncode, "timed_out": False}
            stdout, stderr = process.stdout, process.stderr
        except subprocess.TimeoutExpired as error:
            record = {"name": name, "exit_code": None, "timed_out": True}
            stdout, stderr = error.stdout or b"", error.stderr or b""
            stdout = stdout.decode("utf-8", errors="replace") if isinstance(stdout, bytes) else stdout
            stderr = stderr.decode("utf-8", errors="replace") if isinstance(stderr, bytes) else stderr
        record["elapsed_seconds"] = time.perf_counter() - started
        write(name.upper() + ".stdout.log", stdout)
        write(name.upper() + ".stderr.log", stderr)
        record.update({"stdout_sha256": hashlib.sha256(stdout.encode()).hexdigest(),
                       "stderr_sha256": hashlib.sha256(stderr.encode()).hexdigest()})
        execution["processes"].append(record)
        write("EXECUTION.json", json.dumps(execution, indent=2, sort_keys=True) + "\n")
        if record["exit_code"] != 0:
            break
print(json.dumps({"source_commit": source_commit, "processes": execution["processes"],
                  "files": {p.name: {"bytes": p.stat().st_size,
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in output.iterdir()}}, sort_keys=True))
