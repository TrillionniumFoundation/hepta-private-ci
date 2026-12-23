"""Build one deterministic payload from the exact already-published sources."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
SCIENTIFIC = {
    "QUALIFICATION_PROTOCOL.json": "73bbb0fb306533f41611148dbf82ec0bf87f4a529bcfc67f7aff7c3281c05976",
    "ARCHIVE_PROTOCOL.json": "ba1feae14058cdf64ce5569a09b07c4917196d7562b222d870cfa31de5d6bfc1",
    "vectorized.py": "378a9f94a29cb8618bd53f92016384bb102c25018d90bc97297e221d168b95ef",
    "records.py": "12691f16d6ae8b6da46b2065d96e81c061cb75ef13c6511802310e73642668c4",
    "inputs.py": "d8a5f68342c5538ce817ea7c85d6346084a6e4af4b81263e0f2a26ce0e2ed166",
    "qualify_forward.py": "45b26fd56ce26904bd6fe1cd09df468a6f9b8756fb15da8dcb33d7b898d105f3",
    "benchmark_forward.py": "630786a15abfe22456792f8e3886e09613fcb3e816e2963eeb7278267091a877",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    sources = {name: (ROOT/name).read_bytes() for name in SCIENTIFIC}
    for name, raw in sources.items():
        if sha(raw) != SCIENTIFIC[name]:
            raise ValueError("Published scientific source differs: "+name)
        if name.endswith(".py"):
            ast.parse(raw)
    sources["CLOUD_PROTOCOL.json"] = (ROOT/"CLOUD_PROTOCOL.json").read_bytes()
    protocol = json.loads(sources["CLOUD_PROTOCOL.json"])
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, raw in sorted(sources.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    raw_bundle = memory.getvalue()
    runtime = (ROOT/"cloud_runtime.py").read_bytes()
    ast.parse(runtime)
    config = dict(scientific_source_ref=protocol["scientific_source_ref"],
        source_sha256={name: sha(raw) for name, raw in sources.items()},
        scientific_source_sha256=SCIENTIFIC, source_bundle_bytes=len(raw_bundle),
        source_bundle_sha256=sha(raw_bundle), runtime_template_sha256=sha(runtime),
        inputs=protocol["inputs"], declared_outputs=protocol["execution"]["declared_outputs"],
        artifact_total_byte_limit=protocol["execution"]["artifact_total_byte_limit"])
    prefix = "CONFIG = "+repr(config)+"\nSOURCE_BUNDLE_B64 = "+repr(base64.b64encode(raw_bundle).decode())+"\n"
    payload = prefix.encode()+runtime
    ast.parse(payload)
    if len(payload) > 262144:
        raise ValueError("Payload exceeds the declared source limit")
    (ROOT/"cloud_entry.py").write_bytes(payload)
    receipt = dict(schema="hepta.ndu.hcsn-vectorized.cloud-build.v1", payload_bytes=len(payload),
        payload_sha256=sha(payload), source_bundle_bytes=len(raw_bundle), source_bundle_sha256=sha(raw_bundle),
        scientific_source_ref=protocol["scientific_source_ref"], source_sha256=config["source_sha256"],
        runtime_template_sha256=sha(runtime), declared_outputs=config["declared_outputs"])
    (ROOT/"CLOUD_BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    return receipt


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
