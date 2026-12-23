"""Task-owned matched training experiment; input archive is fixed by its digest."""

import base64
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import subprocess
import sys
import tarfile
import time
import traceback

PAYLOAD = "__PAYLOAD__"
EXPECTED = "__EXPECTED__"
started = time.monotonic()
work = Path.cwd()
root, capture = work / "payload", work / "capture"
record = {"schema": "hepta-matched-training-cloud-v1", "payload_sha256": EXPECTED,
          "request_id": "cell-fcf2-matched-training-20261223-v1",
          "python": sys.version, "platform": platform.platform(),
          "processor": platform.processor(), "requested_device": "cpu",
          "steps": [], "missing_science_artifacts": [], "compute_succeeded": False}
manifest, failure = None, None
try:
    raw = base64.b64decode(PAYLOAD, validate=True)
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("payload digest mismatch")
    root.mkdir()
    capture.mkdir()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        seen = set()
        for member in archive.getmembers():
            path = PurePosixPath(member.name)
            if not member.isfile() or path.is_absolute() or ".." in path.parts or member.name in seen:
                raise ValueError("invalid payload member")
            seen.add(member.name)
            target = root.joinpath(*path.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as src, target.open("xb") as dst:
                dst.write(src.read())
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    for name, expected in manifest["files"].items():
        data = (root / name).read_bytes()
        if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
            raise ValueError("source identity mismatch: " + name)
    record["packages"] = {}
    for name in ("numpy", "scipy"):
        try:
            record["packages"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            record["packages"][name] = None
    env = dict(os.environ)
    limits = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
              "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": ""}
    env.update(limits)
    record["child_environment"] = limits
    for index, command in enumerate(manifest["commands"]):
        remaining = manifest["wall_seconds"] - 15 - (time.monotonic() - started)
        if remaining <= 0:
            raise TimeoutError("experiment time budget exhausted before next step")
        argv = [sys.executable, "-B", str(root / command["entry"]), *command["args"]]
        step = {"index": index, "entry": command["entry"], "args": command["args"]}
        step_started = time.monotonic()
        try:
            with (capture / f"step-{index:02d}.stdout.log").open("xb") as stdout:
                with (capture / f"step-{index:02d}.stderr.log").open("xb") as stderr:
                    result = subprocess.run(argv, cwd=root, env=env, stdout=stdout,
                                            stderr=stderr, timeout=remaining)
            step["returncode"] = result.returncode
        except subprocess.TimeoutExpired:
            step["returncode"], step["timed_out"] = None, True
        step["elapsed_seconds"] = time.monotonic() - step_started
        record["steps"].append(step)
        if step["returncode"] != 0:
            break
    record["missing_science_artifacts"] = [
        name for name in manifest["artifacts"] if not (root / name).is_file()]
    record["compute_succeeded"] = (
        len(record["steps"]) == len(manifest["commands"])
        and all(step["returncode"] == 0 for step in record["steps"])
        and not record["missing_science_artifacts"])
except Exception:
    failure = traceback.format_exc()
    record["error"] = failure
if manifest is not None:
    record["missing_science_artifacts"] = [
        name for name in manifest["artifacts"] if not (root / name).is_file()]
record["elapsed_seconds"] = time.monotonic() - started
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
record["child_cpu_seconds"] = usage.ru_utime + usage.ru_stime
record["child_maxrss_kib_linux"] = usage.ru_maxrss
(work / "CLOUD_EXECUTION.json").write_text(json.dumps(record, indent=2) + "\n")
members = [(work / "CLOUD_EXECUTION.json", "CLOUD_EXECUTION.json")]
if manifest is not None:
    members.append((root / "SOURCE_MANIFEST.json", "SOURCE_MANIFEST.json"))
    for path in sorted((root / manifest["science_root"]).rglob("*")):
        if path.is_symlink():
            raise ValueError("scientific output cannot be a symlink")
        if path.is_file():
            members.append((path, "science/" + path.relative_to(root).as_posix()))
if capture.is_dir():
    members.extend((path, "logs/" + path.name) for path in sorted(capture.iterdir()) if path.is_file())
files = {}
for path, name in members:
    data = path.read_bytes()
    files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
with tarfile.open(work / "CLOUD_OUTPUTS.tar.gz", "w:gz") as archive:
    for path, name in members:
        archive.add(path, arcname=name, recursive=False)
packed = (work / "CLOUD_OUTPUTS.tar.gz").read_bytes()
(work / "CLOUD_MANIFEST.json").write_text(json.dumps({
    "schema": "hepta-matched-training-cloud-output-v1", "files": files,
    "archive": {"bytes": len(packed), "sha256": hashlib.sha256(packed).hexdigest()},
    "all_expected_science_artifacts_present": manifest is not None and not record["missing_science_artifacts"],
    "error": failure}, indent=2) + "\n")
print(json.dumps(record, sort_keys=True))
raise SystemExit(0 if record["compute_succeeded"] else 1)
