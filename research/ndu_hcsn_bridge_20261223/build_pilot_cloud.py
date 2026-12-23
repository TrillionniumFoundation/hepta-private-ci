"""Build the fixed training-cost pilot payload without fetching or executing data."""
import argparse
import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

RAW_ROOT = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(output, receipt_path):
    source = Path(__file__).resolve().parent
    protocol_raw = (source/"PILOT_CLOUD_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    files = {"PILOT_CLOUD_PROTOCOL.json": protocol_raw}
    for name, expected in protocol["pilot_source_sha256"].items():
        raw = (source/name).read_bytes()
        if sha(raw) != expected:
            raise ValueError("Frozen pilot source differs: "+name)
        if name.endswith(".py"):
            compile(raw, name, "exec")
        files[name] = raw
    reference = json.loads(files["SOURCE_MANIFEST.json"])
    if reference["source_ref"] != protocol["phase_reference_ref"] or len(reference["files"]) != 3:
        raise ValueError("Expected the three fixed phase-reference sources")
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(files.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 23, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, raw)
    prior = protocol["archive"]
    config = dict(pilot_source_ref=protocol["pilot_source_ref"],
        protocol_sha256=sha(protocol_raw), source_bundle_sha256=sha(packed.getvalue()),
        source_sha256={name: sha(raw) for name, raw in sorted(files.items())},
        archive_url=RAW_ROOT+prior["ref"]+"/"+prior["git_path"],
        archive_sha256=prior["sha256"], archive_bytes=prior["bytes"],
        phase_reference_ref=reference["source_ref"],
        phase_references={name: dict(**value, url=RAW_ROOT+reference["source_ref"]+"/"+value["git_path"])
                          for name, value in reference["files"].items()},
        declared_outputs=protocol["execution"]["declared_outputs"], artifact_byte_limit=33554432)
    runtime = (source/"pilot_cloud_runtime.py").read_text()
    if len(runtime.splitlines()) >= 500:
        raise ValueError("Pilot wrapper must remain under 500 lines")
    cloud = "CONFIG = "+repr(config)+"\nPAYLOAD = "+repr(base64.b64encode(packed.getvalue()).decode("ascii"))+"\n"+runtime
    compile(cloud, str(output), "exec")
    raw = cloud.encode()
    if len(raw) > 262144:
        raise ValueError("Pilot exceeds the standard source byte limit")
    output.write_bytes(raw)
    receipt = dict(schema="hepta.ndu.hcsn-bridge.cloud-pilot-build.v1",
        payload_name=output.name, payload_bytes=len(raw), payload_sha256=sha(raw),
        runtime_template_sha256=sha(runtime.encode()), source_bundle_bytes=len(packed.getvalue()),
        configuration=config, source_and_protocol_embedded=True, phase_references_downloaded_at_runtime=True,
        data_downloaded_by_builder=False, pilot_or_training_executed_by_builder=False,
        declared_outputs=config["declared_outputs"], runtime_profile="public-ml-600s-work1g-art32m-v1",
        wall_cap_seconds=600, dependency_installation=False)
    receipt_path.write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    return receipt


if __name__ == "__main__":
    source = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=source/"pilot_cloud_entry.py")
    parser.add_argument("--receipt", type=Path, default=source/"PILOT_CLOUD_BUILD_RECEIPT.json")
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.receipt), indent=2))
