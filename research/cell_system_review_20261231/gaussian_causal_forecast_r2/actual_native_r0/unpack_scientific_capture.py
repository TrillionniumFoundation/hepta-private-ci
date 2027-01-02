"""Verify and unpack saved scientific bytes only; never execute machine code."""
import argparse
import base64
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath

LIMIT = 16 * 1024 * 1024


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("transport", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = args.transport.read_bytes()
    if len(raw) > LIMIT:
        raise ValueError("transport size")
    spec = json.loads(raw)
    if spec["schema"] != "forecast.public-scientific-transport.r0":
        raise ValueError("transport schema")
    packed = base64.b64decode(spec["payload_base64"], validate=True)
    if identity(packed) != spec["compressed"]:
        raise ValueError("compressed bytes")
    with gzip.GzipFile(fileobj=io.BytesIO(packed), mode="rb") as stream:
        decoded = stream.read(LIMIT + 1)
    if len(decoded) > LIMIT or identity(decoded) != spec["uncompressed"]:
        raise ValueError("complete uncompressed bytes")
    payload = json.loads(decoded)
    if payload["schema"] != "forecast.public-scientific-captures.r0":
        raise ValueError("capture schema")
    if len(payload["files"]) != spec["files"] or len(payload["blobs"]) != spec["unique_byte_objects"]:
        raise ValueError("capture counts")
    output = args.output.absolute()
    if output.exists() or output.is_symlink() or not output.parent.is_dir():
        raise ValueError("output must be a new directory under an existing parent")
    prepared = []
    seen = set()
    for row in payload["files"]:
        name = row["path"]
        p = PurePosixPath(name)
        if p.is_absolute() or p.as_posix() != name or ".." in p.parts or name in seen:
            raise ValueError("member path")
        seen.add(name)
        obj = payload["blobs"][row["sha256"]]
        data = base64.b64decode(obj["data_base64"], validate=True)
        if identity(data) != {k: row[k] for k in ("bytes", "sha256")} or len(data) != obj["bytes"]:
            raise ValueError("member bytes")
        prepared.append((p, data))
    if sum(len(data) for _, data in prepared) > LIMIT:
        raise ValueError("expanded captures size")
    output.mkdir(mode=0o700)
    for name, data in prepared:
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        if path.read_bytes() != data:
            raise ValueError("written member readback")
    print(json.dumps({"files": len(prepared), "unique_objects": len(payload["blobs"]), "executed_native_calls": 0}))


if __name__ == "__main__":
    main()
