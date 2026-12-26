"""Prepare a self-contained, hash-pinned bounded Colab script without secrets."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    root = here.parents[2]
    frozen = json.loads(args.source_manifest.read_text())
    files = {}
    for path, expected in frozen["files"].items():
        data = (root / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Frozen input changed: " + path)
        files[path] = {"base64": base64.b64encode(data).decode(), "sha256": expected}
    controller = here / "run_qualification.py"
    files[str(controller.relative_to(root))] = {
        "base64": base64.b64encode(controller.read_bytes()).decode(),
        "sha256": hashlib.sha256(controller.read_bytes()).hexdigest()}
    payload = {"files": files, "manifest": frozen}
    encoded = base64.b64encode(zlib.compress(json.dumps(payload, sort_keys=True).encode(), 9)).decode()
    template = '''import base64, hashlib, json, os, pathlib, subprocess, sys, tarfile, time, traceback, zlib
started = time.perf_counter()
payload = json.loads(zlib.decompress(base64.b64decode(PAYLOAD_LITERAL)))
root = pathlib.Path("source").resolve()
root.mkdir(exist_ok=False)
for name, spec in payload["files"].items():
    relative = pathlib.PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid source member")
    data = base64.b64decode(spec["base64"], validate=True)
    if hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError("Input source identity mismatch")
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
manifest = root / "published_manifest.json"
manifest.write_text(json.dumps(payload["manifest"], indent=2))
env = os.environ.copy()
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    env[key] = "1"
output = pathlib.Path("qualification").resolve()
archive = pathlib.Path("dynamic_qvi_qualification_v1.tar.gz").resolve()
command = [sys.executable, str(root / "research/hcsn_boundary_only_20261219/qvi_dynamic_v1/run_qualification.py"), "--source-manifest", str(manifest), "--output", str(output), "--archive", str(archive), "--execution-route", "google_colab_via_hepta_runtime"]
record = {"source_commit": payload["manifest"]["source_commit"], "frozen_sources": {k:v["sha256"] for k,v in payload["files"].items()}, "execution_route": "google_colab_via_hepta_runtime", "provider_receipt_required_separately": True}
try:
    proc = subprocess.run(command, env=env, timeout=1700)
    record["exit_code"] = proc.returncode
except Exception as error:
    record["exception"] = type(error).__name__ + ": " + str(error)
    traceback.print_exc()
if not archive.exists():
    with tarfile.open(archive, "x:gz") as bundle:
        if output.is_dir():
            bundle.add(output, arcname="partial_qualification")
        bundle.add(manifest, arcname="published_manifest.json")
record.update({"bootstrap_wall_seconds": time.perf_counter()-started, "archive_bytes": archive.stat().st_size, "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest()})
pathlib.Path("dynamic_qvi_cloud_receipt.json").write_text(json.dumps(record, indent=2))
print(json.dumps(record), flush=True)
'''
    script = template.replace("PAYLOAD_LITERAL", repr(encoded))
    with args.output.open("x") as output:
        output.write(script)
    print(json.dumps({"script_bytes": args.output.stat().st_size,
                      "script_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "source_count": len(files), "source_commit": frozen["source_commit"]}))


if __name__ == "__main__":
    main()
