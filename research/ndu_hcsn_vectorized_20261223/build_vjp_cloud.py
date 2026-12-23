"""Deterministic envelope builder; reads/AST-checks science without importing it."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
MANIFEST_SHA256 = "77edeaf235a9b55945ba211c856de9d51f74cc8cb16c05f6e19c5f9ae98e109e"
EXPECTED = {"ARCHIVE_PROTOCOL.json", "QUALIFICATION_PROTOCOL.json", "VJP_QUALIFICATION_PROTOCOL.json",
    "backward.py", "benchmark_forward.py", "benchmark_vjp.py", "inputs.py", "qualify_forward.py",
    "qualify_vjp.py", "records.py", "vectorized.py", "vjp_cases.py", "vjp_finite_difference.py",
    "vjp_inputs.py", "vjp_records.py", "vjp_structure.py"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    manifest_raw = (ROOT/"VJP_SOURCE_MANIFEST.json").read_bytes()
    if sha(manifest_raw) != MANIFEST_SHA256:
        raise ValueError("Published VJP closure differs")
    manifest = json.loads(manifest_raw)["files"]
    if set(manifest) != EXPECTED:
        raise ValueError("The frozen sixteen scientific files are required")
    sources = {"VJP_SOURCE_MANIFEST.json": manifest_raw}
    for name, identity in manifest.items():
        raw = (ROOT/name).read_bytes()
        if len(raw) != identity["bytes"] or sha(raw) != identity["sha256"]:
            raise ValueError("Published scientific source differs: "+name)
        if name.endswith(".py"):
            ast.parse(raw)
        sources[name] = raw
    scientific = {name: sha(raw) for name, raw in sources.items()}
    sources["VJP_CLOUD_PROTOCOL.json"] = (ROOT/"VJP_CLOUD_PROTOCOL.json").read_bytes()
    protocol = json.loads(sources["VJP_CLOUD_PROTOCOL.json"])
    if (protocol["source_manifest_sha256"] != MANIFEST_SHA256
            or protocol["qualification_protocol_sha256"] != scientific["VJP_QUALIFICATION_PROTOCOL.json"]
            or protocol["execution_identity"]["ordinal"] != 2):
        raise ValueError("Qualification-only revalidation protocol binding differs")
    outputs = ["vectorized_vjp_results.zip", "execution_status.json", "runner_stdout.txt", "runner_stderr.txt"]
    if (protocol["execution"]["declared_outputs"] != outputs
            or protocol["execution"]["artifact_total_byte_limit"] != 33554432):
        raise ValueError("Frozen four-file/32 MiB transport gate differs")
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, raw in sorted(sources.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    raw_bundle = memory.getvalue()
    runtime = (ROOT/"vjp_cloud_runtime.py").read_bytes()
    ast.parse(runtime)
    config = dict(scientific_source_ref=protocol["scientific_source_ref"],
        source_manifest_sha256=MANIFEST_SHA256, execution_identity=protocol["execution_identity"],
        source_sha256={name: sha(raw) for name, raw in sources.items()},
        scientific_source_sha256=scientific, source_bundle_bytes=len(raw_bundle),
        source_bundle_sha256=sha(raw_bundle), runtime_template_sha256=sha(runtime),
        inputs=protocol["inputs"], declared_outputs=outputs,
        artifact_total_byte_limit=protocol["execution"]["artifact_total_byte_limit"])
    prefix = "CONFIG = "+repr(config)+"\nSOURCE_BUNDLE_B64 = "+repr(base64.b64encode(raw_bundle).decode())+"\n"
    payload = prefix.encode()+runtime
    ast.parse(payload)
    if len(payload) > 262144:
        raise ValueError("Payload exceeds the declared source limit")
    (ROOT/"vjp_cloud_entry.py").write_bytes(payload)
    receipt = dict(schema="hepta.ndu.hcsn-vectorized.vjp-cloud-build.v1", payload_bytes=len(payload),
        payload_sha256=sha(payload), source_bundle_bytes=len(raw_bundle), source_bundle_sha256=sha(raw_bundle),
        scientific_source_ref=protocol["scientific_source_ref"], source_manifest_sha256=MANIFEST_SHA256,
        source_sha256=config["source_sha256"], runtime_template_sha256=sha(runtime),
        declared_outputs=outputs, execution_ordinal=2, benchmark_requested=False,
        scientific_workload_executed=False)
    (ROOT/"VJP_CLOUD_BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    return receipt


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
