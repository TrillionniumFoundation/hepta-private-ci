"""Package one new paired trace; building does not import or execute the model."""
import argparse
import ast
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path
import zlib

BASE = "research/cell_system_review_20261229/native_bready_integration/"
NEW = "research/cell_system_review_20261229/native_multilayer_trace_v1/"
TOOL = "tools/hcsn/native_multilayer_trace_20261229/"
REQUEST_ID = "cell-rsi-bready-multilayer-1596-v1"
ARTIFACT = "rsi_native_bready_multilayer_1596_v1.zip"
PINS = {
    "tools/hcsn/native_bready_20261229/driver.py": "d8661a2610a9afcc5286818f046ee4b0aa17416ec9918cca036b3889970a5a9e",
    "tools/hcsn/native_bready_20261229/domain_v2.py": "64c2ecad72985653db0b6405d8fe58fb139f7326cd2b34240d6b32bb79b6cfeb",
    "tools/hcsn/native_bready_20261229/managed_session.py": "f0407f1f5376d2f8232edf3b45ae984efa81455b8de76bc9e071955b001b135a",
    BASE + "pinned_upstream/model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    BASE + "pinned_upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    BASE + "witness/candidate.so": "13d854ab3a678b81c9aea5ea0a611965c7ada1b1e6a65f1a061648cea879073f",
    TOOL + "trace.py": "c6cecc1f45375472e7c2c8b32bfe1ad20872b21f18caf374165597fda5547557",
}
EXTRA = (TOOL + "bundle.py", NEW + "PLAN_ZH.md", NEW + "TRACE_SCHEMA.json")

BOOTSTRAP = r'''"""Frozen one-shot paired trace; interval verification is a separate consumer."""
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
root = pathlib.Path("hepta_bready_multilayer_1596_v1")
root.mkdir(exist_ok=False)
manifest = {}
for relative, item in entries.items():
    path = pathlib.PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or str(path) != relative:
        raise ValueError("invalid package path")
    data = base64.b64decode(item["data"], validate=True)
    if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
        raise ValueError("package file identity mismatch")
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    manifest[relative] = dict(bytes=len(data), sha256=item["sha256"])
result = root / "result"
result.mkdir()

def write_json(path, value):
    path.write_bytes((json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())

write_json(result / "INPUT_MANIFEST.json", manifest)
arguments = [
    sys.executable, "-B", "-m", "tools.hcsn.native_multilayer_trace_20261229.trace",
    "--image", "research/cell_system_review_20261229/native_bready_integration/witness/candidate.so",
    "--input-manifest", "result/INPUT_MANIFEST.json",
    "--output", "result/capture",
]
start = time.perf_counter_ns()
error, returned = None, None
stdout, stderr = b"", b""
timed_out = False
try:
    process = subprocess.run(arguments, cwd=root, capture_output=True, timeout=240)
    stdout, stderr, returned = process.stdout, process.stderr, process.returncode
except subprocess.TimeoutExpired as exception:
    stdout, stderr = exception.stdout or b"", exception.stderr or b""
    timed_out = True
    error = traceback.format_exc()
except BaseException:
    error = traceback.format_exc()
(result / "command_0.stdout.log").write_bytes(stdout)
(result / "command_0.stderr.log").write_bytes(stderr)
record = dict(schema="hepta.hcsn.native-multilayer-cloud-execution.v1",
    request_id="cell-rsi-bready-multilayer-1596-v1",
    source_payload_sha256=EXPECTED, platform=platform.platform(),
    python=platform.python_version(), command=arguments, return_code=returned,
    timeout_seconds=240, timed_out=timed_out, error=error,
    stdout_bytes=len(stdout), stderr_bytes=len(stderr),
    command_wall_ns=str(time.perf_counter_ns()-start),
    all_commands_passed=returned==0 and error is None,
    new_hia_proof=False, training_performed=False, production_adoption=False,
    numerical_contract_certified=False)
write_json(result / "EXECUTION.json", record)
files = {}
for path in sorted(result.rglob("*")):
    if path.is_file():
        data = path.read_bytes()
        files[path.relative_to(result).as_posix()] = dict(
            bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
write_json(result / "OUTPUT_MANIFEST.json", files)
with zipfile.ZipFile("rsi_native_bready_multilayer_1596_v1.zip", "x",
                     compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
    for path in sorted(result.rglob("*")):
        if path.is_file():
            archive.write(path, path.relative_to(result).as_posix())
print(json.dumps(record, sort_keys=True))
if not record["all_commands_passed"]:
    raise SystemExit(1)
'''


def build(root, output):
    output.mkdir(parents=True, exist_ok=False)
    entries, manifest = {}, {}
    for relative in (*PINS, *EXTRA):
        data = (root / relative).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if relative in PINS and digest != PINS[relative]:
            raise ValueError("pinned input changed: " + relative)
        if relative == TOOL + "bundle.py" and data != Path(__file__).read_bytes():
            raise ValueError("bundle generator identity differs from packaged generator")
        if relative.endswith(".py"):
            ast.parse(data, filename=relative)
        manifest[relative] = dict(bytes=len(data), sha256=digest)
        entries[relative] = dict(manifest[relative], data=base64.b64encode(data).decode("ascii"))
    raw = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()
    source = BOOTSTRAP.replace("__PAYLOAD__", repr(base64.b64encode(
        zlib.compress(raw, 9)).decode("ascii"))).replace(
        "__EXPECTED__", repr(hashlib.sha256(raw).hexdigest())).encode()
    ast.parse(source, filename="submission.py")
    (output / "submission.py").write_bytes(source)
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed, mode="wb", filename="", mtime=0, compresslevel=9) as handle:
        handle.write(source)
    (output / "submission.py.gz").write_bytes(compressed.getvalue())
    (output / "INPUT_MANIFEST.json").write_bytes(
        (json.dumps(manifest, sort_keys=True, indent=2)+"\n").encode())
    record = dict(schema="hepta.hcsn.native-multilayer-bundle.v1",
        request_id=REQUEST_ID, artifact=ARTIFACT, source_bytes=len(source),
        source_sha256=hashlib.sha256(source).hexdigest(),
        source_gzip_bytes=len(compressed.getvalue()),
        source_gzip_sha256=hashlib.sha256(compressed.getvalue()).hexdigest(),
        payload_sha256=hashlib.sha256(raw).hexdigest(), input_files=len(manifest),
        preferred_provider="colab", accelerator="cpu", timeout_seconds=300,
        resource_profile="public-ml-600s-work1g-art32m-v1",
        model_seed=2026122901, input_seed=2026122902,
        execution_started=False, model_imported_by_bundle=False,
        new_hia_proof=False, training_performed=False, production_adoption=False,
        numerical_contract_certified=False)
    (output / "BUNDLE_IDENTITY.json").write_bytes(
        (json.dumps(record, sort_keys=True, indent=2)+"\n").encode())
    print(json.dumps(record, sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.root.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
