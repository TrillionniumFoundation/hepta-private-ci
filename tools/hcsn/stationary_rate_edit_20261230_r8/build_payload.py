"""Build a readable frozen-source transport; default action is inspection only."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

DIRECTORY = "tools/hcsn/stationary_rate_edit_20261230_r8"
REQUEST_ID = "hcsn-stationary-rate-r8-20261230-v1"
SCIENCE_COMMIT = "9927af0c2d28224a120741e2a7822b918aac02b0"
FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
FIELD_BYTES = 6858811

PREFIX = '''"""Frozen stationary-rate transport; no downloads, installs or retry."""
import hashlib, importlib.util, json, sys
from pathlib import Path
'''
SUFFIX = '''
root = Path.cwd().resolve()/("source-"+REQUEST_ID)
if root.is_symlink():
    raise RuntimeError("Source root cannot be redirected")
root.mkdir(parents=True, exist_ok=True)
for relative, text in FILES.items():
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise RuntimeError("Unsafe transport path")
    path = root/rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
        raise RuntimeError("Redirected source or data path")
    raw = text.encode("utf-8")
    if hashlib.sha256(raw).hexdigest() != HASHES[relative]:
        raise RuntimeError("Transport bytes differ from the fixed digest")
    if path.exists():
        if not path.is_file() or path.read_bytes() != raw:
            raise RuntimeError("Refuse replacing different source or input")
    else:
        with path.open("xb") as handle:
            handle.write(raw)
    if path.read_bytes() != raw:
        raise RuntimeError("Materialized bytes differ")
manifest = root/DIRECTORY/"EXECUTION_MANIFEST.json"
runner = root/DIRECTORY/"run_isolated.py"
field = root/"inputs/FIELD.json"
spec = importlib.util.spec_from_file_location("hcsn_r8_owned_runner", runner)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
sys.argv = [str(runner), "--root", str(root), "--field", str(field),
            "--manifest", str(manifest), "--manifest-sha256", MANIFEST_SHA256,
            "--provider-label", PROVIDER]
if ACTION == "execute":
    sys.argv += ["--execute", "--work", str(Path.cwd().resolve()/("run-"+REQUEST_ID)),
                 "--archive", str(Path.cwd().resolve()/"STATIONARY_RATE_R8_V1.zip")]
elif ACTION != "inspect":
    raise RuntimeError("Unregistered transport action")
returncode = module.main()
if returncode:
    raise RuntimeError("Frozen execution rejected; retain original files and receipt")
'''


def build(root, field, manifest_sha256, action, provider):
    if (len(manifest_sha256) != 64 or any(c not in "0123456789abcdef" for c in manifest_sha256)
            or action not in ("inspect", "execute") or not provider or "\n" in provider):
        raise ValueError("Explicit frozen manifest digest and plain provider label required")
    root, field = Path(root).resolve(), Path(field).resolve()
    manifest_path = root/DIRECTORY/"EXECUTION_MANIFEST.json"
    raw_manifest = manifest_path.read_bytes()
    if hashlib.sha256(raw_manifest).hexdigest() != manifest_sha256:
        raise RuntimeError("Frozen manifest changed")
    manifest = json.loads(raw_manifest)
    if (manifest["request_id"] != REQUEST_ID or manifest["science_commit"] != SCIENCE_COMMIT
            or manifest["field"]["sha256"] != FIELD_SHA or manifest["field"]["bytes"] != FIELD_BYTES):
        raise RuntimeError("Manifest identity differs")
    files, hashes = {}, {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or row["path"] in files:
            raise RuntimeError("Unsafe or duplicate source path")
        path = root/relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise RuntimeError("Source missing or redirected")
        data = path.read_bytes()
        if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise RuntimeError("Source does not match frozen manifest: "+row["path"])
        files[row["path"]] = data.decode("utf-8")
        hashes[row["path"]] = row["sha256"]
    if not field.is_file() or field.stat().st_size != FIELD_BYTES:
        raise RuntimeError("Original FIELD byte size differs")
    data = field.read_bytes()
    if len(data) != FIELD_BYTES or hashlib.sha256(data).hexdigest() != FIELD_SHA:
        raise RuntimeError("Original FIELD SHA256 differs")
    files["inputs/FIELD.json"], hashes["inputs/FIELD.json"] = data.decode("utf-8"), FIELD_SHA
    relative_manifest = DIRECTORY+"/EXECUTION_MANIFEST.json"
    files[relative_manifest] = raw_manifest.decode("utf-8")
    hashes[relative_manifest] = manifest_sha256
    text = PREFIX
    for name, value in (("REQUEST_ID", REQUEST_ID), ("SCIENCE_COMMIT", SCIENCE_COMMIT),
                        ("DIRECTORY", DIRECTORY), ("MANIFEST_SHA256", manifest_sha256),
                        ("ACTION", action), ("PROVIDER", provider)):
        text += name+" = "+repr(value)+"\n"
    text += "FILES = "+json.dumps(files, ensure_ascii=False, separators=(",", ":"))+"\n"
    text += "HASHES = "+json.dumps(hashes, separators=(",", ":"))+"\n"+SUFFIX
    ast.parse(text)
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--field", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--action", choices=("inspect", "execute"), default="inspect")
    parser.add_argument("--provider", default="unspecified CPU execution")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    text = build(args.root, args.field, args.manifest_sha256, args.action, args.provider)
    raw = text.encode("utf-8")
    if args.output.exists() and args.output.read_bytes() != raw:
        raise RuntimeError("Refuse replacing a different transport")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(raw)
    print(json.dumps(dict(mode="source/data transport and AST only; zero science",
        request_id=REQUEST_ID, science_commit=SCIENCE_COMMIT, payload_action=args.action,
        payload_bytes=len(raw), payload_sha256=hashlib.sha256(raw).hexdigest(),
        manifest_sha256=args.manifest_sha256)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
