"""Export the canonical HCSN F32 research inventory for the Rust reader.

Run from the repository root with PYTHONPATH=. and NumPy installed. Use an
externally retained digest and a stable, caller-approved local directory.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from tools.hcsn.foundation_20261227.artifacts import read_manifest


def project(m, digest):
    tensors = m["tensors"]
    counts = m["counts"]
    index = bytearray(b"hepta.hcsn.frame-index.v2\0")
    index.extend(digest)
    index.extend(struct.pack(
        ">IIIIQQQQQ", m["max_chunk_bytes"], len(tensors), counts["chunks"],
        len({t["owner"] for t in tensors}), counts["physical_bytes"],
        counts["parameter_scalars"], counts["buffer_scalars"],
        counts["nonzero_parameter_scalars"], counts["nonzero_buffer_scalars"],
    ))
    for t in tensors:
        name = t["name"].encode("ascii")
        shape = t["shape"]
        index.extend(struct.pack(">I", len(name)))
        index.extend(name)
        index.extend(struct.pack(">III", t["owner"], int(t["category"] == "buffer"), len(shape)))
        for n in shape:
            index.extend(struct.pack(">Q", n))
        index.extend(bytes.fromhex(t["payload_sha256"]))
        index.extend(struct.pack(">I", len(t["chunks"])))
        for c in t["chunks"]:
            index.extend(struct.pack(">QIII", c["offset"], c["count"], c["nonzero"], c["file_bytes"]))
            index.extend(bytes.fromhex(c["sha256"]))
        if len(index) > 32 << 20:
            raise ValueError("index exceeds 32 MiB")
    return bytes(index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("manifest_sha256")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = read_manifest(args.directory)
    path = args.directory / "manifest.json"
    with path.open("rb") as handle:
        raw = handle.read((32 << 20) + 1)
    if len(raw) > 32 << 20 or hashlib.sha256(raw).hexdigest() != args.manifest_sha256:
        raise ValueError("manifest identity")
    if manifest != json.loads(raw):
        raise ValueError("directory changed")
    data = project(manifest, bytes.fromhex(args.manifest_sha256))
    with args.output.open("xb") as handle:
        handle.write(data)
    print(json.dumps(dict(manifest=args.manifest_sha256,
                          index=hashlib.sha256(data).hexdigest(), index_bytes=len(data),
                          physical_bytes=manifest["counts"]["physical_bytes"])))


if __name__ == "__main__":
    main()
