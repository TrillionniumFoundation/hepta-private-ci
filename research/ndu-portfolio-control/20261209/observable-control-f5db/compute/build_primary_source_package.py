"""Rebuild the exact source-only primary gate archive; does not import science."""
from pathlib import Path
import argparse
import hashlib
import io
import json
import tarfile

PIN = "c8824ff7e835d29f862ab7f482ce562467866b98081dcae7182cb7029d06bbbe"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = args.source / "SOURCE_MANIFEST.json"
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != PIN:
        raise ValueError("Frozen primary source manifest changed")
    spec = json.loads(manifest.read_bytes())
    expected = {**spec["files"], "SOURCE_MANIFEST.json": PIN}
    present = {str(p.relative_to(args.source)) for p in args.source.rglob("*") if p.is_file()}
    if present != set(expected):
        raise ValueError("Source member set changed")
    members = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise FileExistsError(args.output)
    with args.output.open("xb") as raw, tarfile.open(fileobj=raw, mode="w:xz") as archive:
        for name, digest in sorted(expected.items()):
            path = args.source / name
            data = path.read_bytes()
            if path.is_symlink() or hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Source changed: " + name)
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            info.mtime = 0
            archive.addfile(info, io.BytesIO(data))
            members.append({"path": name, "bytes": len(data), "sha256": digest})
    receipt = {
        "schema": "hepta.primary-joint-gate.portable-source-only.v1",
        "source_manifest_sha256": PIN, "archive": args.output.name,
        "archive_bytes": args.output.stat().st_size,
        "archive_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "members": members, "private_checkpoints_included": False,
        "neural_execution_or_alpha_reservation": False,
    }
    receipt_path = args.output.with_name("SOURCE_PACKAGE.json")
    with receipt_path.open("x", encoding="utf-8") as output:
        json.dump(receipt, output, sort_keys=True, indent=2)
        output.write("\n")
    print(json.dumps({key: value for key, value in receipt.items() if key != "members"}, sort_keys=True))

if __name__ == "__main__":
    main()
