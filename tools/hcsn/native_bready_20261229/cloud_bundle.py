"""Freeze the bounded qualification payload for the supported Colab lifecycle."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib

PINS = json.loads("{\"tools/hcsn/native_bready_20261229/driver.py\":{\"bytes\":4454,\"sha256\":\"d8661a2610a9afcc5286818f046ee4b0aa17416ec9918cca036b3889970a5a9e\"},\"tools/hcsn/native_bready_20261229/qualify.py\":{\"bytes\":13508,\"sha256\":\"6dc441c99e13eb7adc3310485220c4e046115033d7a1485b9ecb47018abfb174\"},\"tools/hcsn/native_bready_20261229/test_driver.py\":{\"bytes\":3209,\"sha256\":\"95708f5198e8c790757c1cf7551e0b5fb0ef7d0bb844ad30ad1f20561f057b2a\"},\"research/cell_system_review_20261229/native_bready_integration/pinned_upstream/model.py\":{\"bytes\":13012,\"sha256\":\"3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3\"},\"research/cell_system_review_20261229/native_bready_integration/pinned_upstream/config.py\":{\"bytes\":4854,\"sha256\":\"82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e\"},\"research/cell_system_review_20261229/native_bready_integration/witness/candidate.so\":{\"bytes\":13728,\"sha256\":\"13d854ab3a678b81c9aea5ea0a611965c7ada1b1e6a65f1a061648cea879073f\"},\"research/cell_system_review_20261229/native_bready_integration/witness/inputs/workload.json\":{\"bytes\":73282,\"sha256\":\"482d59f7f6d007cf1874dc8e2094d2d0604e1728851faf425a434318b42573cf\"}}")
REQUEST_ID = "cell-rsi-bready-witness-1596-v1"
ARTIFACT = "rsi_native_bready_witness_1596_v1.zip"

BOOTSTRAP = '''"""Original bounded HIA-witness qualification, including native abort children."""
import base64
import hashlib
import json
import pathlib
import platform
import subprocess
import sys
import time
import traceback
import zipfile
import zlib

PAYLOAD = __PAYLOAD__
EXPECTED = __EXPECTED__
raw = zlib.decompress(base64.b64decode(PAYLOAD, validate=True))
if hashlib.sha256(raw).hexdigest() != EXPECTED:
    raise ValueError("source payload identity mismatch")
entries = json.loads(raw)
root = pathlib.Path("hepta_bready_witness_1596_v1")
root.mkdir(exist_ok=False)
manifest = {}
for relative, item in entries.items():
    parts = pathlib.PurePosixPath(relative)
    if parts.is_absolute() or ".." in parts.parts or str(parts) != relative:
        raise ValueError("invalid package path")
    data = base64.b64decode(item["data"], validate=True)
    if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        raise ValueError("package file identity mismatch")
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    manifest[relative] = {"bytes": len(data), "sha256": item["sha256"]}
result = root / "result"
result.mkdir()
(result / "INPUT_MANIFEST.json").write_text(json.dumps(manifest, sort_keys=True, indent=2)+"\\n")
base = "research/cell_system_review_20261229/native_bready_integration/witness/"
commands = [
    ["-B", "-m", "unittest", "tools.hcsn.native_bready_20261229.test_driver", "-v"],
    ["-B", "-m", "tools.hcsn.native_bready_20261229.qualify",
     "--image", base+"candidate.so", "--fixture", base+"inputs/workload.json",
     "--output", "result/qualification"],
]
receipts = []
error = None
try:
    for index, arguments in enumerate(commands):
        start = time.perf_counter_ns()
        process = subprocess.run([sys.executable, *arguments], cwd=root,
                                 capture_output=True, timeout=240)
        (result / f"command_{index}.stdout.log").write_bytes(process.stdout)
        (result / f"command_{index}.stderr.log").write_bytes(process.stderr)
        receipts.append(dict(command=[sys.executable, *arguments],
            return_code=process.returncode, wall_ns=str(time.perf_counter_ns()-start),
            stdout_bytes=len(process.stdout), stderr_bytes=len(process.stderr)))
        if process.returncode:
            break
except BaseException:
    error = traceback.format_exc()
record = dict(schema="hepta.affine-witness.cloud-execution.v1",
    request_id="cell-rsi-bready-witness-1596-v1", source_payload_sha256=EXPECTED,
    platform=platform.platform(), python=platform.python_version(),
    commands=receipts, error=error, rsi_established=False,
    all_commands_passed=error is None and len(receipts)==2 and
        all(item["return_code"]==0 for item in receipts))
(result / "EXECUTION.json").write_text(json.dumps(record, sort_keys=True, indent=2)+"\\n")
with zipfile.ZipFile("rsi_native_bready_witness_1596_v1.zip", "x",
                     compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted(result.rglob("*")):
        if path.is_file():
            archive.write(path, str(path.relative_to(result)))
print(json.dumps(record, sort_keys=True))
if not record["all_commands_passed"]:
    raise SystemExit(1)
'''

def build(root, output):
    output.mkdir(parents=True, exist_ok=False)
    entries = {}
    for relative, pin in PINS.items():
        data = (root / relative).read_bytes()
        if len(data) != pin["bytes"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError("pinned input changed: " + relative)
        entries[relative] = dict(pin, data=base64.b64encode(data).decode("ascii"))
    raw = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()
    source = BOOTSTRAP.replace("__PAYLOAD__", repr(base64.b64encode(
        zlib.compress(raw, 9)).decode("ascii"))).replace(
        "__EXPECTED__", repr(hashlib.sha256(raw).hexdigest())).encode()
    compile(source, "submission.py", "exec")
    (output / "submission.py").write_bytes(source)
    (output / "INPUT_MANIFEST.json").write_text(json.dumps(PINS, sort_keys=True, indent=2)+"\n")
    record = dict(schema="hepta.affine-witness.cloud-bundle.v1",
        request_id=REQUEST_ID, artifact=ARTIFACT, source_bytes=len(source),
        source_sha256=hashlib.sha256(source).hexdigest(),
        payload_sha256=hashlib.sha256(raw).hexdigest(), files=len(PINS),
        preferred_provider="colab", accelerator="cpu", timeout_seconds=300,
        resource_profile="public-ml-600s-work1g-art32m-v1",
        upstream_commit="50f227d0d4720e7cc95cd6181b8d2b6ea206ea8a",
        full_hcsn_learning_graph_native=False, production_owner_authority=False)
    (output / "BUNDLE_IDENTITY.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    print(json.dumps(record, sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.root.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
