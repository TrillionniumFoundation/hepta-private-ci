"""Build a self-contained, source-pinned HeptaRuntime CPU qualification task."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

FILES = [
    "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py",
    "tools/hcsn/rollover_oracle_20261228/oracle.py",
    "tools/hcsn/theta_memory_20261229/memory.py",
    "tools/hcsn/resolvent_flow_20261230/resolvent.py",
    "tools/hcsn/resolvent_flow_20261230/verify.py",
    "tools/hcsn/theta_variable_projection_20261230/projection.py",
    "tools/hcsn/theta_variable_projection_20261230/qualify.py",
    "tools/hcsn/time_ordered_flow_20261230/flow.py",
    "tools/hcsn/time_ordered_flow_20261230/qualify.py",
    "tools/hcsn/time_ordered_flow_20261230/PROTOCOL.json",
]

SEQUENCE_FILES = [
    "tools/hcsn/time_ordered_flow_20261230/flow.py",
    "tools/hcsn/time_ordered_flow_20261230/sequence.py",
    "tools/hcsn/time_ordered_flow_20261230/qualify_sequence.py",
    "tools/hcsn/time_ordered_flow_20261230/SEQUENCE_PROTOCOL.json",
]

SENSITIVITY_FILES = [
    "tools/hcsn/time_ordered_flow_20261230/flow.py",
    "tools/hcsn/time_ordered_flow_20261230/sensitivity.py",
    "tools/hcsn/time_ordered_flow_20261230/qualify_sensitivity.py",
    "tools/hcsn/time_ordered_flow_20261230/SENSITIVITY_PROTOCOL.json",
]

CORE_STAGES = [
    ("time_flow", "tools.hcsn.time_ordered_flow_20261230.qualify", "time_flow.json"),
    ("resolvent", "tools.hcsn.resolvent_flow_20261230.verify", "resolvent.json"),
    ("theta", "tools.hcsn.theta_variable_projection_20261230.qualify", "theta"),
]

SEQUENCE_STAGES = [
    ("sequence", "tools.hcsn.time_ordered_flow_20261230.qualify_sequence", "sequence.json"),
]

SENSITIVITY_STAGES = [
    ("sensitivity", "tools.hcsn.time_ordered_flow_20261230.qualify_sensitivity", "sensitivity.json"),
]

DRIVER = '''import base64, hashlib, io, json, os, pathlib, platform, subprocess, sys, time, zipfile
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
started = time.perf_counter()
output = pathlib.Path.cwd()
source = output / "frozen_sources"
source.mkdir(exist_ok=False)
payload = base64.b64decode(PAYLOAD)
if hashlib.sha256(payload).hexdigest() != ARCHIVE_SHA:
    raise RuntimeError("source archive identity mismatch")
with zipfile.ZipFile(io.BytesIO(payload)) as archive:
    archive.extractall(source)
manifest = json.loads((source / "source_manifest.json").read_text())
for name, expected in manifest.items():
    raw = (source/name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected["sha256"]:
        raise RuntimeError("source identity mismatch: " + name)
(output/"source_manifest.json").write_text(json.dumps(manifest, indent=2)+"\\n")
results = []
for name, module, target in STAGES:
    print("starting " + name, flush=True)
    tick = time.perf_counter()
    process = subprocess.run([sys.executable, "-m", module, "--output", str(output/target)],
        cwd=source, capture_output=True, text=True, timeout=300)
    print(process.stdout, flush=True)
    if process.stderr:
        print(process.stderr, file=sys.stderr, flush=True)
    results.append({"stage": name, "returncode": process.returncode,
        "elapsed_seconds": time.perf_counter()-tick,
        "stdout_sha256": hashlib.sha256(process.stdout.encode()).hexdigest(),
        "stderr_sha256": hashlib.sha256(process.stderr.encode()).hexdigest()})
summary = {"schema": "hepta.hcsn.free-boundary.cloud.v1", "suite": SUITE, "stages": results,
    "all_succeeded": all(item["returncode"] == 0 for item in results),
    "elapsed_seconds": time.perf_counter()-started,
    "python": platform.python_version(), "platform": platform.platform(),
    "archive_sha256": ARCHIVE_SHA, "scope": "CPU numerical qualification; no GPU claim"}
(output/"result_summary.json").write_text(json.dumps(summary, indent=2)+"\\n")
print(json.dumps(summary), flush=True)
raise SystemExit(not summary["all_succeeded"])
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite", choices=("core", "sequence", "sensitivity"), default="core")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    files = {"core": FILES, "sequence": SEQUENCE_FILES,
             "sensitivity": SENSITIVITY_FILES}[args.suite]
    stages = {"core": CORE_STAGES, "sequence": SEQUENCE_STAGES,
              "sensitivity": SENSITIVITY_STAGES}[args.suite]
    buffer, manifest = io.BytesIO(), {}
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in files:
            raw = (root/name).read_bytes()
            manifest[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            archive.writestr(name, raw)
        archive.writestr("source_manifest.json", json.dumps(manifest, sort_keys=True))
    payload = buffer.getvalue()
    prefix = "PAYLOAD = " + repr(base64.b64encode(payload).decode()) + "\n"
    prefix += "ARCHIVE_SHA = " + repr(hashlib.sha256(payload).hexdigest()) + "\n"
    prefix += "SUITE = " + repr(args.suite) + "\nSTAGES = " + repr(stages) + "\n"
    text = prefix + DRIVER
    if len(text.encode()) > 262144:
        raise ValueError("task exceeds the Colab source budget")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as handle:
        handle.write(text)
    print(json.dumps({"source_bytes": len(text.encode()), "files": len(files), "suite": args.suite,
                      "task_sha256": hashlib.sha256(text.encode()).hexdigest()}))


if __name__ == "__main__":
    main()
