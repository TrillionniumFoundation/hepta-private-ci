"""Pure I/O gate; no prepare, oracle, HIA, model, native or solver call."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys

COMMIT = "1cf2598d4d1d075938250a25dab40d488a8ad955"
MANIFEST = "a9ac23e7dce5d24c13a47f3af2e981f0ab1a03f69009ddc263c32b1027c3dea6"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--publication", type=Path, required=True)
    parser.add_argument("--adapter-source", type=Path, required=True)
    parser.add_argument("--adapter-publication", type=Path, required=True)
    args = parser.parse_args()
    if not args.root.is_absolute() or ".." in args.root.parts:
        raise ValueError("absolute fresh task root required")
    for parent in args.root.parents:
        if parent.is_symlink():
            raise ValueError("symlink ancestor rejected")
    if sys.version_info < (3, 10):
        raise ValueError("Python 3.10 or newer required by unchanged source")
    raw = (args.source / "SOURCE_MANIFEST.json").read_bytes()
    if digest(raw) != MANIFEST:
        raise ValueError("scientific source manifest mismatch")
    publication = json.loads(args.publication.read_bytes())
    if (publication["publication_verified"] is not True
            or publication["commit"] != COMMIT
            or publication["source_manifest_sha256"] != MANIFEST
            or publication["repository"] != "TrillionniumFoundation/hepta-private-ci"):
        raise ValueError("actual scientific publication required")
    manifest = json.loads(raw)
    for row in manifest["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe manifest member")
        path = args.source / relative
        if not path.is_file() or path.is_symlink():
            raise ValueError("non-regular source member")
        content = path.read_bytes()
        if len(content) != row["bytes"] or digest(content) != row["sha256"]:
            raise ValueError("source member mismatch")
    adapter_publication = json.loads(args.adapter_publication.read_bytes())
    adapter_raw = (args.adapter_source / "SOURCE_MANIFEST.json").read_bytes()
    adapter_sha = digest(adapter_raw)
    if (adapter_publication["publication_verified"] is not True
            or adapter_publication["source_manifest_sha256"] != adapter_sha
            or adapter_publication["repository"] != "TrillionniumFoundation/hepta-private-ci"
            or len(adapter_publication["commit"]) != 40
            or any(c not in "0123456789abcdef" for c in adapter_publication["commit"])):
        raise ValueError("actual adapter publication required")
    adapter_manifest = json.loads(adapter_raw)
    for row in adapter_manifest["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe adapter member")
        path = args.adapter_source / relative
        if not path.is_file() or path.is_symlink():
            raise ValueError("non-regular adapter member")
        content = path.read_bytes()
        if len(content) != row["bytes"] or digest(content) != row["sha256"]:
            raise ValueError("adapter member mismatch")
    args.root.mkdir(mode=0o700, parents=False, exist_ok=False)
    for name in ("adapter", "control", "requests", "references", "retained", "calls", "io_gate"):
        (args.root / name).mkdir(mode=0o700)
    output = args.root / "io_gate"
    executable = Path(sys.executable).resolve(strict=True)
    environment = {
        "python_version": sys.version, "executable": str(executable),
        "executable_sha256": digest(executable.read_bytes()), "platform": platform.platform(),
        "PYTHONDONTWRITEBYTECODE": os.environ.get("PYTHONDONTWRITEBYTECODE"),
        "scientific_source_manifest": MANIFEST, "scientific_commit": COMMIT,
        "source_members_checked": len(manifest["files"]),
        "adapter_source_manifest": adapter_sha,
        "adapter_commit": adapter_publication["commit"],
        "adapter_members_checked": len(adapter_manifest["files"]),
        "source_imports": 0, "prepare_oracle_hia_native_vm_solver_calls": 0,
    }
    stdout = json_bytes({"kind": "io_only_stdout", "payload": "\u20ac" * 6000})
    stderr = ("\u96ea" * 5000 + "\n").encode("utf-8")
    write(output / "ENVIRONMENT.json", json_bytes(environment))
    write(output / "stdout.expected.bin", stdout)
    write(output / "stderr.expected.bin", stderr)
    write(output / "OUTPUT_MANIFEST.json", json_bytes({
        "schema": "hepta-hia-remote-io-fixture-v1",
        "stdout": {"bytes": len(stdout), "sha256": digest(stdout)},
        "stderr": {"bytes": len(stderr), "sha256": digest(stderr)},
        "scientific_execution": 0,
        "note": "This is a transport fixture, not PREPARATION or HIA admission."
    }))
    sys.stdout.buffer.write(stdout)
    sys.stdout.buffer.flush()
    sys.stderr.buffer.write(stderr)
    sys.stderr.buffer.flush()


if __name__ == "__main__":
    main()
