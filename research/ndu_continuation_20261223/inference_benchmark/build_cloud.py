"""Build a deterministic, reviewable benchmark payload without downloading data."""
import argparse
import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

RAW_ROOT = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
PREFIX = "research/ndu_continuation_20261223"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(output, receipt_path):
    source = Path(__file__).resolve().parent
    names = ("benchmark.py", "prepared.py", "records.py", "PROTOCOL.json", "README_ZH.md",
             "test_benchmark.py", "SOURCE_AUDIT.json", "SYNTHETIC_TESTS.json")
    files = {name: (source/name).read_bytes() for name in names}
    protocol = json.loads(files["PROTOCOL.json"])
    inputs = protocol["inputs"]
    for name, raw in files.items():
        if name.endswith(".py"):
            compile(raw, name, "exec")
            if len(raw.splitlines()) >= 500:
                raise ValueError("Benchmark source must remain under 500 lines: "+name)
    for name, expected in inputs["hia_file_sha256"].items():
        if sha((source.parent/"hia_gate"/name).read_bytes()) != expected:
            raise ValueError("Fixed local HIA reference differs: "+name)
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(files.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 23, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, raw)
    config = dict(
        protocol_sha256=sha(files["PROTOCOL.json"]), parent_source_ref=inputs["parent_source_ref"],
        source_sha256={name: sha(raw) for name, raw in sorted(files.items())},
        source_bundle_sha256=sha(packed.getvalue()),
        confirmation_ref=inputs["confirmation_commit"],
        confirmation_url=RAW_ROOT+inputs["confirmation_commit"]+"/"+PREFIX+"/evidence/confirmation/confirmation_results.zip",
        confirmation_sha256=inputs["confirmation_zip_sha256"],
        confirmation_bytes=inputs["confirmation_zip_bytes"],
        hia_ref=inputs["hia_source_ref"],
        hia_root_url=RAW_ROOT+inputs["hia_source_ref"]+"/"+PREFIX+"/hia_gate/",
        hia_file_sha256=inputs["hia_file_sha256"], artifact_byte_limit=33554432)
    runtime = (source/"cloud_runtime.py").read_text()
    if len(runtime.splitlines()) >= 500:
        raise ValueError("Runtime template must remain under 500 lines")
    cloud = "CONFIG = "+repr(config)+"\nPAYLOAD = "+repr(base64.b64encode(packed.getvalue()).decode("ascii"))+"\n"+runtime
    compile(cloud, str(output), "exec")
    raw = cloud.encode()
    if len(raw) > 262144:
        raise ValueError("Payload exceeds the standard profile's source limit")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    receipt = dict(schema="hepta.ndu.inference-benchmark.cloud-build.v1",
        payload_name=output.name, payload_bytes=len(raw), payload_sha256=sha(raw),
        runtime_template_sha256=sha(runtime.encode()), source_bundle_bytes=len(packed.getvalue()),
        configuration=config, declared_outputs=["benchmark_results.zip", "execution_status.json"],
        data_downloaded_by_builder=False, confirmation_rows_evaluated_by_builder=False,
        runtime_profile="public-ml-600s-work1g-art32m-v1", wall_cap_seconds=600,
        failure_contract="Continuous status and initial diagnostic ZIP; failed output stays explicitly diagnostic. Complete scientific artifacts are never pruned.")
    receipt_path.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    return receipt


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=root/"cloud_entry.py")
    parser.add_argument("--receipt", type=Path, default=root/"CLOUD_BUILD_RECEIPT.json")
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.receipt), indent=2))
