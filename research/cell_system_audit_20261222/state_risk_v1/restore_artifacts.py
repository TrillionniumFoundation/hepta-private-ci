"""Restore frozen binary evidence from exact, bounded JSON hex parts."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inside(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError("artifact path leaves the chosen root")
    return path


def restore(manifest_path, root):
    root = root.resolve()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema") != "hepta.cell-binary-transport.v1":
        raise ValueError("unsupported binary transport")
    pending = []
    for item in manifest["files"]:
        raw_parts = []
        for index, part in enumerate(item["parts"]):
            transport = inside(root, part["path"]).read_bytes()
            if digest(transport) != part["transport_sha256"]:
                raise ValueError("transport bytes changed")
            record = json.loads(transport)
            if record["artifact"] != item["path"] or record["index"] != index:
                raise ValueError("transport order or identity changed")
            raw = bytes.fromhex(record["hex"])
            if len(raw) != part["bytes"] or digest(raw) != part["sha256"]:
                raise ValueError("decoded part changed")
            raw_parts.append(raw)
        raw = b"".join(raw_parts)
        if len(raw) != item["bytes"] or digest(raw) != item["sha256"]:
            raise ValueError("assembled artifact changed")
        destination = inside(root, item["path"])
        if destination.exists() and destination.read_bytes() != raw:
            raise FileExistsError(f"different existing artifact: {item['path']}")
        pending.append((destination, raw))
    for destination, raw in pending:
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as output:
                output.write(raw)
    return {"status": "restored_and_verified", "files": len(pending),
            "bytes": sum(len(raw) for _, raw in pending),
            "manifest_sha256": digest(manifest_path.read_bytes())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    print(json.dumps(restore(args.manifest, args.root), sort_keys=True))
