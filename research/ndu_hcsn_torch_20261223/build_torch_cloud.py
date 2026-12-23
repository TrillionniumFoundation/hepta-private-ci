"""Build the exact public Torch payload without importing scientific modules."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve().parent
PREFIX = ROOT.name+"/"
OWN = ("torch_cloud_io.py", "torch_cloud_runtime.py", "torch_cloud_validation.py",
       "TORCH_CLOUD_PROTOCOL.json", "TORCH_STATIC_CAPACITY.json")
REVIEW = ("build_torch_cloud.py", "test_torch_cloud_wrapper.py",
          "TORCH_CLOUD_README_ZH.md", "static_torch_capacity.py",
          "TORCH_STATIC_CAPACITY_ZH.md")


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def build():
    protocol = json.loads((ROOT/"TORCH_CLOUD_PROTOCOL.json").read_bytes())
    manifest_name = "TORCH_QUALIFICATION_SOURCE_MANIFEST.json"
    raw = (ROOT/manifest_name).read_bytes()
    if identity(raw) != protocol["scientific_source_manifest"]:
        raise ValueError("The frozen 22-file scientific manifest differs")
    closure = json.loads(raw)
    if len(closure["files"]) != 22:
        raise ValueError("The frozen scientific source count differs")
    sources = {}
    for name, expected in closure["files"].items():
        path = ROOT.parent/name
        if path.is_symlink():
            raise ValueError("Source symlinks are forbidden")
        content = path.read_bytes()
        if identity(content) != expected:
            raise ValueError("Frozen scientific source differs: "+name)
        sources[name] = content.decode("utf-8")
    sources[PREFIX+manifest_name] = raw.decode("utf-8")
    for name in OWN:
        sources[PREFIX+name] = (ROOT/name).read_bytes().decode("utf-8")
    if identity(sources[PREFIX+"TORCH_STATIC_CAPACITY.json"].encode())["sha256"] != protocol["static_capacity"]["receipt_sha256"]:
        raise ValueError("Static capacity source receipt differs")
    bundle = json.dumps(sources, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=True).encode()
    config = dict(schema="hepta.ndu.torch-public-cloud-config.v1",
        scientific_public_commit=protocol["scientific_public_commit"],
        scientific_sources=closure["files"],
        source_manifest=protocol["scientific_source_manifest"],
        embedded_sources={name: identity(text.encode("utf-8"))
                          for name, text in sources.items()},
        source_bundle=identity(bundle), inputs=protocol["public_inputs"],
        vjp_audit=protocol["vjp_audit"], environment=protocol["environment"],
        cloud_protocol=identity((ROOT/"TORCH_CLOUD_PROTOCOL.json").read_bytes()),
        independent_torch_reader=protocol["independent_torch_reader"])
    payload = base64.b64encode(zlib.compress(bundle, 9)).decode("ascii")
    prefix = "import json, sys\nCONFIG = json.loads("+repr(json.dumps(
        config, sort_keys=True, separators=(",", ":")))+")\nPAYLOAD = "+repr(payload)+"\n"
    entry = (prefix+sources[PREFIX+"torch_cloud_io.py"]+
             "\nsys.modules['torch_cloud_io'] = sys.modules[__name__]\n"+
             sources[PREFIX+"torch_cloud_runtime.py"]).encode("utf-8")
    if len(entry) > protocol["max_source_bytes"]:
        raise ValueError("Payload exceeds the installed 256KiB source contract")
    ast.parse(entry, filename="torch_cloud_entry.py")
    for name, text in sources.items():
        if name.endswith(".py"):
            ast.parse(text, filename=name)
    freeze = {name: identity(text.encode("utf-8")) for name, text in sources.items()}
    for name in REVIEW:
        raw = (ROOT/name).read_bytes()
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
        freeze[PREFIX+name] = identity(raw)
    freeze[PREFIX+"torch_cloud_entry.py"] = identity(entry)
    return entry, dict(schema="hepta.ndu.torch-cloud-freeze.v1",
        scientific_source_manifest=protocol["scientific_source_manifest"],
        scientific_files_unchanged=22, embedded_files=len(sources),
        files=freeze, scope="Static source closure; no scientific execution")


def main():
    entry, freeze = build()
    (ROOT/"torch_cloud_entry.py").write_bytes(entry)
    raw = (json.dumps(freeze, sort_keys=True, indent=2)+"\n").encode()
    (ROOT/"TORCH_CLOUD_FREEZE_MANIFEST.json").write_bytes(raw)
    print(json.dumps(dict(payload=identity(entry), freeze=identity(raw),
                          files=len(freeze["files"]),
                          embedded_files=freeze["embedded_files"]), sort_keys=True))


if __name__ == "__main__":
    main()
