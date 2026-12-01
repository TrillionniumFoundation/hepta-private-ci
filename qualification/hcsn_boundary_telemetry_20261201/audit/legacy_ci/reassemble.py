"""Verify and reconstruct the exact retained cargo-deny logs."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path


def checked(data, size, digest):
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Retained log size or SHA256 mismatch")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    manifest = json.loads((here / "log_manifest.json").read_text())
    outputs = []
    for item in manifest["logs"]:
        chunks = []
        for part in item["parts"]:
            path = Path(part["path"])
            if path.name != str(path):
                raise ValueError("Part path must be a simple filename")
            chunks.append(checked((here / path).read_bytes(), part["bytes"], part["sha256"]))
        encoded = checked(b"".join(chunks), item["encoded_bytes"], item["encoded_sha256"])
        raw = checked(gzip.decompress(encoded), item["raw_bytes"], item["raw_sha256"])
        name = item["raw_name"]
        if Path(name).name != name:
            raise ValueError("Raw log path must be a simple filename")
        outputs.append((name, raw))
    args.output.mkdir(parents=True, exist_ok=False)
    for name, raw in outputs:
        (args.output / name).write_bytes(raw)
    print(json.dumps({"verified_logs": len(outputs), "output": str(args.output)}))


if __name__ == "__main__":
    main()
