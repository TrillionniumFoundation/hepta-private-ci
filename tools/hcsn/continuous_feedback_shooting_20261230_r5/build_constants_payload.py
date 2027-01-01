"""Plaintext source transport builder. Default payload only inspects; no science here."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

DIRECTORY = "tools/hcsn/continuous_feedback_shooting_20261230_r5"
REQUEST_ID = "hcsn-shooting-constants-20261230-v1"
SCIENCE_COMMIT = "22d8988d0e3186328a0d6f5919c100c4e7e69e35"

PREFIX = '''"""Frozen constant-shooting transport; no downloads, installs or automatic retry."""
import hashlib, importlib.util, json, sys
from pathlib import Path
'''

SUFFIX = '''
root = Path.cwd().resolve()/("source-"+REQUEST_ID)
if root.is_symlink():
    raise RuntimeError("Source root cannot be a symlink")
root.mkdir(parents=True, exist_ok=True)
for relative, content in FILES.items():
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise RuntimeError("Unsafe transport path")
    path = root/rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise RuntimeError("Redirected source path")
    payload = content.encode("utf-8")
    if hashlib.sha256(payload).hexdigest() != HASHES[relative]:
        raise RuntimeError("Transport source hash mismatch")
    if path.exists():
        if not path.is_file() or path.read_bytes() != payload:
            raise RuntimeError("Refuse replacing different existing source")
    else:
        with path.open("xb") as handle:
            handle.write(payload)
    if path.read_bytes() != payload:
        raise RuntimeError("Materialized source differs")
manifest = root/DIRECTORY/"CONSTANTS_EXECUTION_MANIFEST.json"
runner = root/DIRECTORY/"run_constants_isolated.py"
spec = importlib.util.spec_from_file_location("hcsn_field_owned_runner", runner)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
sys.argv = [str(runner), "--root", str(root), "--manifest", str(manifest),
            "--manifest-sha256", MANIFEST_SHA256, "--provider-label", PROVIDER]
if ACTION == "execute":
    sys.argv += ["--execute", "--work", str(Path.cwd().resolve()/("run-"+REQUEST_ID)),
                 "--archive", str(Path.cwd().resolve()/"SHOOTING_CONSTANTS_R5_V1.zip")]
elif ACTION != "inspect":
    raise RuntimeError("Unregistered payload action")
returncode = module.main()
if returncode != 0:
    raise RuntimeError("Owned execution rejected; retain raw output and archive")
'''


def build(root, manifest_sha256, action, provider):
    if (len(manifest_sha256) != 64
            or any(c not in "0123456789abcdef" for c in manifest_sha256)):
        raise ValueError("Published complete manifest SHA256 required")
    if action not in ("inspect", "execute") or not provider or "\n" in provider:
        raise ValueError("Explicit registered action and plain provider label required")
    root = Path(root).resolve()
    manifest_path = root/DIRECTORY/"CONSTANTS_EXECUTION_MANIFEST.json"
    manifest_bytes = manifest_path.read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != manifest_sha256:
        raise RuntimeError("Manifest differs from supplied frozen digest")
    manifest = json.loads(manifest_bytes)
    if (manifest["request_id"] != REQUEST_ID or manifest["science_commit"] != SCIENCE_COMMIT
            or manifest["mpmath_version"] != "1.3.0"):
        raise RuntimeError("Manifest identity mismatch")
    files, hashes = {}, {}
    for row in manifest["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or row["path"] in files:
            raise RuntimeError("Unsafe or duplicate manifest path")
        path = root/relative
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise RuntimeError("Source missing or redirected: "+row["path"])
        payload = path.read_bytes()
        if len(payload) != row["bytes"] or hashlib.sha256(payload).hexdigest() != row["sha256"]:
            raise RuntimeError("Frozen source differs: "+row["path"])
        files[row["path"]] = payload.decode("utf-8")
        hashes[row["path"]] = row["sha256"]
    relative_manifest = DIRECTORY+"/CONSTANTS_EXECUTION_MANIFEST.json"
    files[relative_manifest] = manifest_bytes.decode("utf-8")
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
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--action", choices=("inspect", "execute"), default="inspect")
    parser.add_argument("--provider", default="unspecified CPU execution")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    text = build(args.root, args.manifest_sha256, args.action, args.provider)
    if args.output.exists() and args.output.read_bytes() != text.encode("utf-8"):
        raise RuntimeError("Refuse replacing a different payload")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(text.encode("utf-8"))
    print(json.dumps({"mode": "build and AST only; zero science",
                      "request_id": REQUEST_ID, "science_commit": SCIENCE_COMMIT,
                      "payload_action": args.action, "payload_bytes": len(text.encode("utf-8")),
                      "payload_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                      "manifest_sha256": args.manifest_sha256, "path": str(args.output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
