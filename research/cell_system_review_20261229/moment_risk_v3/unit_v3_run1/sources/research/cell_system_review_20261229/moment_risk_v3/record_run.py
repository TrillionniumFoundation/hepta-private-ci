"""Record a fresh bounded V3 run and preserve its source and failure evidence."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import time

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SOURCE_DIR = "experiments/multimodal_output_portfolio/moment_ndu_risk_20261229"
EVIDENCE_DIR = "research/cell_system_review_20261229/moment_risk_v3"


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    if not args.label.replace("_", "").isalnum():
        raise ValueError("simple fresh run label required")
    output = HERE / args.label
    output.mkdir(exist_ok=False)
    v2_manifest = HERE.parent / "moment_risk_v2/SOURCE_MANIFEST.json"
    frozen = {e["path"]: {"bytes": e["bytes"], "sha256": e["sha256"]}
              for e in json.loads(v2_manifest.read_text())["entries"]}
    frozen[v2_manifest.relative_to(ROOT).as_posix()] = identity(v2_manifest)
    if frozen[v2_manifest.relative_to(ROOT).as_posix()]["sha256"] != "7284c4b0c7f26597b2f2fb55135e703196ee38c8d9f172527c06c5ecdabefd4f":
        raise ValueError("V2 manifest identity changed before execution")
    if any(identity(ROOT / p) != expected for p, expected in frozen.items()):
        raise ValueError("V2 frozen bytes changed before execution")
    sources = {}
    for relative in [f"{SOURCE_DIR}/moment_risk_v3.py", f"{SOURCE_DIR}/moment_risk_v3_tests.py",
                     f"{EVIDENCE_DIR}/PRE_RUN_PROTOCOL.json", f"{EVIDENCE_DIR}/record_run.py"]:
        source = ROOT / relative
        saved = output / "sources" / relative
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(source.read_bytes())
        sources[relative] = identity(saved)
    command = ["python3", "-B", f"{SOURCE_DIR}/moment_risk_v3_tests.py"]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clock = time.perf_counter()
    timed_out = False
    try:
        completed = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=180)
        code, stdout, stderr = completed.returncode, completed.stdout, completed.stderr
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        code, stdout, stderr = 124, exc.stdout or b"", exc.stderr or b""
    elapsed = time.perf_counter() - clock
    for name, data in [("stdout.log", stdout), ("stderr.log", stderr)]:
        (output / name).write_bytes(data)
    receipt = {"schema": "hepta.moment-risk-v3.bounded-execution.v1",
        "cwd": "repository root", "argv": command, "started_utc": started,
        "elapsed_seconds": elapsed, "exit_code": code, "timed_out": timed_out,
        "python": platform.python_version(), "execution_kind": "local CPU; no Rust, training or cloud",
        "sources_before_execution": sources,
        "sources_unchanged_after_execution": all(identity(ROOT / p) == x for p, x in sources.items()),
        "v2_frozen_files": len(frozen),
        "v2_frozen_bytes_unchanged_after_execution": all(identity(ROOT / p) == x for p, x in frozen.items()),
        "streams": {name: identity(output / name) for name in ("stdout.log", "stderr.log")}}
    (output / "EXECUTION.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))
    print(stderr.decode(errors="replace"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
