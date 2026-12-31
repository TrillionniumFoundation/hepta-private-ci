"""Reconstruct the exact retained transport patch from its three public byte pieces."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    mapping = json.loads((root / "PATCH_ORIGINAL_MAP_V1.json").read_bytes())
    chunks = []
    for row in mapping["pieces"]:
        raw = (root / row["relative_path"]).read_bytes()
        if (len(raw), hashlib.sha256(raw).hexdigest()) != (row["bytes"], row["sha256"]):
            raise ValueError("original patch piece identity")
        chunks.append(raw)
    raw = b"".join(chunks)
    original = mapping["original_identity"]
    if (len(raw), hashlib.sha256(raw).hexdigest()) != (original["bytes"], original["sha256"]):
        raise ValueError("complete original patch identity")
    target = Path(args.output)
    with target.open("xb") as stream:
        stream.write(raw)
    if target.read_bytes() != raw:
        raise ValueError("original patch readback")
    print(json.dumps({"path": str(target), **original, "science_calls": 0}))


if __name__ == "__main__":
    main()
