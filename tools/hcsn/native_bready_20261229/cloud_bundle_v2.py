"""Freeze a separate v2 experiment; preserve the original strict-domain run."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zipfile
import zlib

from .cloud_bundle import BOOTSTRAP

PINS = json.loads("{\"tools/hcsn/native_bready_20261229/driver.py\":{\"bytes\":4454,\"sha256\":\"d8661a2610a9afcc5286818f046ee4b0aa17416ec9918cca036b3889970a5a9e\"},\"tools/hcsn/native_bready_20261229/qualify.py\":{\"bytes\":13508,\"sha256\":\"6dc441c99e13eb7adc3310485220c4e046115033d7a1485b9ecb47018abfb174\"},\"tools/hcsn/native_bready_20261229/domain_v2.py\":{\"bytes\":1214,\"sha256\":\"64c2ecad72985653db0b6405d8fe58fb139f7326cd2b34240d6b32bb79b6cfeb\"},\"tools/hcsn/native_bready_20261229/qualify_domain_v2.py\":{\"bytes\":7991,\"sha256\":\"11ffd14ed23e78a2d146b869bd9849e1a9460246c17844852578ca9119e8caed\"},\"tools/hcsn/native_bready_20261229/test_domain_v2.py\":{\"bytes\":2034,\"sha256\":\"2b660e5e5e48955435a9791c571f22f1ed22670c86e4612724871f148e280487\"},\"research/cell_system_review_20261229/native_bready_integration/pinned_upstream/model.py\":{\"bytes\":13012,\"sha256\":\"3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3\"},\"research/cell_system_review_20261229/native_bready_integration/pinned_upstream/config.py\":{\"bytes\":4854,\"sha256\":\"82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e\"},\"research/cell_system_review_20261229/native_bready_integration/witness/candidate.so\":{\"bytes\":13728,\"sha256\":\"13d854ab3a678b81c9aea5ea0a611965c7ada1b1e6a65f1a061648cea879073f\"},\"research/cell_system_review_20261229/native_bready_integration/cloud/results/qualification/COEFFICIENT_GRID.json\":{\"bytes\":260991,\"sha256\":\"1eb79ebf67a5be56613fe0f277c7663baeef60ab8b85930be3c2e106e76a8be1\"}}")
GRID = "research/cell_system_review_20261229/native_bready_integration/cloud/results/qualification/COEFFICIENT_GRID.json"
ARCHIVE = "research/cell_system_review_20261229/native_bready_integration/cloud/RESULTS_ORIGINAL.zip"
ORIGINAL_ARCHIVE_SHA256 = "e7de3b1c946f1929c9c64e84cf0a6390a8d6e7b7fbd181930ab3f1008fa1f9c1"
REQUEST_ID = "cell-rsi-bready-domain-1596-v2"
ARTIFACT = "rsi_native_bready_domain_1596_v2.zip"


def build(root, output):
    output.mkdir(parents=True, exist_ok=False)
    entries = {}
    for relative, pin in PINS.items():
        path = root / relative
        if not path.exists() and relative == GRID:
            original = root / ARCHIVE
            if hashlib.sha256(original.read_bytes()).hexdigest() != ORIGINAL_ARCHIVE_SHA256:
                raise ValueError("original v1 archive identity changed")
            with zipfile.ZipFile(original) as archive:
                data = archive.read("qualification/COEFFICIENT_GRID.json")
        else:
            data = path.read_bytes()
        if len(data) != pin["bytes"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError("pinned input changed: " + relative)
        entries[relative] = dict(pin, data=base64.b64encode(data).decode("ascii"))
    commands = [
        ["-B","-m","unittest","tools.hcsn.native_bready_20261229.test_domain_v2","-v"],
        ["-B","-m","tools.hcsn.native_bready_20261229.qualify_domain_v2",
         "--image","research/cell_system_review_20261229/native_bready_integration/witness/candidate.so",
         "--original-grid",GRID,"--output","result/qualification"],
    ]
    before, rest = BOOTSTRAP.split("commands = [", 1)
    unused_commands, after = rest.split("receipts = []", 1)
    template = before + "commands = " + repr(commands) + "\nreceipts = []" + after
    template = template.replace("cell-rsi-bready-witness-1596-v1", REQUEST_ID)
    template = template.replace("hepta_bready_witness_1596_v1", "hepta_bready_domain_1596_v2")
    template = template.replace("rsi_native_bready_witness_1596_v1.zip", ARTIFACT)
    template = template.replace("hepta.affine-witness.cloud-execution.v1",
                                "hepta.affine-witness.domain-cloud-execution.v2")
    raw = json.dumps(entries, sort_keys=True, separators=(",", ":")).encode()
    source = template.replace("__PAYLOAD__", repr(base64.b64encode(
        zlib.compress(raw,9)).decode("ascii"))).replace(
        "__EXPECTED__", repr(hashlib.sha256(raw).hexdigest())).encode()
    compile(source,"submission.py","exec")
    (output/"submission.py").write_bytes(source)
    (output/"INPUT_MANIFEST.json").write_text(json.dumps(PINS,sort_keys=True,indent=2)+"\n")
    record = dict(schema="hepta.affine-witness.domain-cloud-bundle.v2",
        request_id=REQUEST_ID, artifact=ARTIFACT, source_bytes=len(source),
        source_sha256=hashlib.sha256(source).hexdigest(),
        payload_sha256=hashlib.sha256(raw).hexdigest(),files=len(PINS),
        original_v1_archive_sha256=ORIGINAL_ARCHIVE_SHA256,
        preferred_provider="colab",accelerator="cpu",timeout_seconds=300,
        resource_profile="public-ml-600s-work1g-art32m-v1",
        native_core_or_proof_changed=False, full_network_error_theorem_claimed=False)
    (output/"BUNDLE_IDENTITY.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    print(json.dumps(record,sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    build(args.root.resolve(),args.output.resolve())


if __name__ == "__main__":
    main()
