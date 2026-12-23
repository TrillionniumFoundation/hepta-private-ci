"""Build the reviewable confirmation payload without fetching any data."""

import argparse
import base64
import hashlib
import io
import json
import subprocess
import zipfile
from pathlib import Path

PARENT_REF = "d215b4eb4595fc53379b8e3577704c262d8c8871"
V2_ARTIFACT_REF = "0eecc565edfaec2532f54b2418de8d63f732dd13"
PREFIX = "research/ndu_continuation_20261223"
PROTOCOL_SHA256 = "d2cde87cfedbc1f6449d4c45fb995cd669f5077b3595a6fe4793c54644f6f611"
CONFIRMATION_SHA256 = {
    "confirmation.py": "0aff52fa90e03f27e231fc26df4bd65d1a81c90b131aa7def27006085c08a1ef",
    "confirmation_data.py": "6df949dd3924cccebd80a063e5fe0150c8e1c3f426de6441f364439c7873755c",
}
RAW_ROOT = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(output, receipt_path):
    source = Path(__file__).resolve().parent
    repo = source.parents[2]
    protocol_raw = (source / "PROTOCOL.json").read_bytes()
    if sha(protocol_raw) != PROTOCOL_SHA256:
        raise ValueError("The frozen confirmation protocol changed")
    protocol = json.loads(protocol_raw)
    files = {}
    for name, expected in protocol["provenance"]["v2_source_sha256"].items():
        raw = subprocess.run(["git", "-C", str(repo), "show", f"{PARENT_REF}:{PREFIX}/{name}"],
                             check=True, capture_output=True).stdout
        if sha(raw) != expected:
            raise ValueError("Frozen V2 source differs: " + name)
        files[name] = raw
    for name in ("confirmation.py", "confirmation_data.py", "PROTOCOL.json", "README_ZH.md",
                 "test_confirmation.py", "PREEXECUTION_RECEIPT.json"):
        raw = (source / name).read_bytes()
        if name in CONFIRMATION_SHA256 and sha(raw) != CONFIRMATION_SHA256[name]:
            raise ValueError("Reviewed confirmation module differs: " + name)
        files["confirmation/" + name] = raw
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(files.items()):
            entry = zipfile.ZipInfo(name, (2026, 12, 23, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            archive.writestr(entry, raw)
    config = dict(
        parent_source_ref=PARENT_REF, confirmation_protocol_sha256=PROTOCOL_SHA256,
        source_sha256={name: sha(raw) for name, raw in sorted(files.items())},
        source_bundle_sha256=sha(packed.getvalue()), v2_artifact_ref=V2_ARTIFACT_REF,
        old_archive_url=RAW_ROOT + "c11481263abbf48c01b4b5ae5c928df5b2810f0b/research/ndu_completion_20261219/joint_control_digits_20261220/evidence/hepta-ndu-joint-20261220.tar.xz",
        old_archive_sha256="fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b",
        old_archive_bytes=9199020,
        v2_archive_url=RAW_ROOT + V2_ARTIFACT_REF + "/" + PREFIX + "/evidence/v2/continuation_results.zip",
        v2_archive_sha256="3db4507fb59dd7a48503292bdcaac281e757a93df0773073defab259a190acef",
        v2_archive_bytes=2587128,
        official_zip_url="https://archive.ics.uci.edu/static/public/80/optical+recognition+of+handwritten+digits.zip",
        artifact_byte_limit=33554432)
    payload = base64.b64encode(packed.getvalue()).decode("ascii")
    runtime = (source / "cloud_runtime.py").read_text()
    cloud = "CONFIG = " + repr(config) + "\nPAYLOAD = " + repr(payload) + "\n" + runtime
    compile(cloud, str(output), "exec")
    raw = cloud.encode()
    if len(raw) > 262144:
        raise ValueError("Payload exceeds the standard profile's source limit")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(raw)
    receipt = dict(
        schema="hepta.ndu.confirmation.cloud-build.v1", payload_name=output.name,
        payload_bytes=len(raw), payload_sha256=sha(raw),
        runtime_template_sha256=sha(runtime.encode()), source_bundle_bytes=len(packed.getvalue()),
        configuration=config, declared_outputs=["confirmation_results.zip", "execution_status.json"],
        data_downloaded_by_builder=False, official_data_read_by_builder=False,
        runtime_profile="public-ml-600s-work1g-art32m-v1", wall_cap_seconds=600,
        failure_contract="Continuous status and an initial diagnostic ZIP survive interruption. Completed failures retain explicit diagnostics; complete scientific output is never pruned.")
    receipt_path.write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")
    return receipt


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=root / "cloud_entry.py")
    parser.add_argument("--receipt", type=Path, default=root / "CLOUD_BUILD_RECEIPT.json")
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.receipt), indent=2))
