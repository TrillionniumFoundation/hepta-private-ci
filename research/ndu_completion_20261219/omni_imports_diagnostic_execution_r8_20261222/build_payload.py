"""Byte-only normal runner code construction; no imports from staged science."""
import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    p = argparse.ArgumentParser()
    for name in ("stage", "receipt", "template", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    for name in ("receipt-sha256", "publication", "freeze-sha256", "template-sha256"):
        p.add_argument("--" + name, required=True)
    args = p.parse_args()
    frozen_raw = (args.stage / "source/SOURCE_FREEZE.json").read_bytes()
    assert ident(frozen_raw)["sha256"] == args.freeze_sha256
    frozen = json.loads(frozen_raw)
    assert frozen["schema"] == "hepta.omni.fulltext.freeze.v1"
    expected = {"source/" + n: r for n, r in frozen["sources"].items()}
    expected.update({"inputs/" + n: r for n, r in frozen["inputs"].items()})
    expected["source/SOURCE_FREEZE.json"] = ident(frozen_raw)
    receipt = args.receipt.read_bytes()
    assert ident(receipt)["sha256"] == args.receipt_sha256
    decoded = json.loads(receipt)
    assert decoded["schema"] == "hepta.omni.fulltext.publication.v1" and decoded["source_publication"] == args.publication
    expected["publication/RECEIPT.json"] = ident(receipt)
    main_url = "https://huggingface.co/lijiang/Omni-Diffusion/resolve/2233ee1ae2aa2b63e00466197afdeea0ca9e0901/"
    audio_url = "https://huggingface.co/FunAudioLLM/SenseVoiceSmall/resolve/b89267fa807589e4cdafce084da4ed022326d062/"
    bodies, fetch = {}, {}
    for name, row in sorted(expected.items()):
        path = args.stage / name
        raw = receipt if name == "publication/RECEIPT.json" else path.read_bytes()
        assert ident(raw) == row and (name == "publication/RECEIPT.json" or (path.is_file() and not path.is_symlink()))
        public = name.startswith("inputs/assets/audio/") or (name.startswith("inputs/assets/text/")
                  and not name.endswith("generation_config.json"))
        if public:
            fetch[name] = {**row, "url": (audio_url if "/audio/" in name else main_url) + Path(name).name}
        else:
            bodies[name] = raw
    assert len(expected) == 53 and len(fetch) == 8 and len(bodies) == 45
    assert sum(map(len, bodies.values())) <= 2097152
    packed_io = io.BytesIO()
    with tarfile.open(fileobj=packed_io, mode="w:xz") as bundle:
        for name, raw in sorted(bodies.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mode, item.mtime = len(raw), 0o600, 0
            bundle.addfile(item, io.BytesIO(raw))
    packed = packed_io.getvalue()
    replay = {}
    with tarfile.open(fileobj=io.BytesIO(packed), mode="r:xz") as bundle:
        for item in bundle:
            assert item.isfile() and item.name not in replay
            replay[item.name] = ident(bundle.extractfile(item).read())
    assert replay == {name: expected[name] for name in bodies}
    spec = {"schema": "hepta.omni.imports-diagnostic.normal-runner-inputs.v1", "files": expected, "fetch": fetch,
            "source_freeze_sha256": args.freeze_sha256, "source_publication": args.publication,
            "publication_receipt_sha256": args.receipt_sha256, "checkpoint_tensor_payload_included": False}
    template = args.template.read_bytes()
    assert ident(template)["sha256"] == args.template_sha256
    ast.parse(template.decode(), filename="bootstrap_template.py")
    code = template.decode().replace("__SPEC_JSON__", json.dumps(spec, sort_keys=True, separators=(",", ":")))
    code = code.replace("__CAPSULE_SHA256__", ident(packed)["sha256"]).replace("__CAPSULE_B64__", base64.b64encode(packed).decode())
    ast.parse(code, filename="colab_imports_diagnostic.py")
    data = code.encode()
    assert len(data) <= 262144 and "__SPEC_JSON__" not in code and "__CAPSULE_B64__" not in code
    args.output.mkdir(parents=True, exist_ok=False)
    for name, raw in (("colab_imports_diagnostic.py", data), ("INPUTS.json", (json.dumps(spec,sort_keys=True,separators=(",", ":"))+"\n").encode())):
        with (args.output / name).open("xb") as handle:
            handle.write(raw)
    result = {"schema": "hepta.omni.imports-diagnostic.normal-runner-byte-build.v1", "passed": True,
              "payload": ident(data), "capsule": ident(packed), "template": ident(template),
              "source_freeze_sha256": args.freeze_sha256, "publication_receipt": ident(receipt),
              "source_publication": args.publication, "all_members_reverified": 45,
              "public_asset_count": 8, "public_asset_bytes": sum(r["bytes"] for r in fetch.values()),
              "candidate_imports": 0, "network_calls": 0, "model_calls": 0}
    with (args.output / "BUILD_RESULT.json").open("x") as handle:
        json.dump(result, handle, sort_keys=True, separators=(",", ":"));handle.write("\n")
    print(json.dumps(result,sort_keys=True))


if __name__ == "__main__":
    main()
