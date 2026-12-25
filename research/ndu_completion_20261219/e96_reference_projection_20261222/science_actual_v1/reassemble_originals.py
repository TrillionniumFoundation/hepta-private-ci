"""Restore all 27 original E96 outputs from exact published bytes."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath

MANIFEST_BYTES = 3332
MANIFEST_SHA = "604c3212c97a86a1def0eca7e4783c3fb66ce7be8cca31fd559d944a99a442ab"
TOTAL_FILES, TOTAL_BYTES = 27, 27534128


def relative(name):
    path = PurePosixPath(name)
    if not isinstance(name, str) or path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError("unsafe relative artifact path")
    if str(path) != name or not path.parts:
        raise ValueError("noncanonical artifact path")
    return Path(*path.parts)


def check(raw, pin):
    if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("original byte identity mismatch")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="A new directory for the 27 original files")
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    manifest_raw = check((base / "MANIFEST.json").read_bytes(),
                         dict(bytes=MANIFEST_BYTES, sha256=MANIFEST_SHA))
    manifest = json.loads(manifest_raw)
    parts = {}
    for seed in (7103, 8207, 9301):
        group = json.loads((base / "binary_parts" / str(seed) / "PARTS.json").read_bytes())
        if group["schema"] != "hepta.e96.original-binary-parts.v1":
            raise ValueError("unexpected part schema")
        for entry in group["files"]:
            name = entry["original_path"]
            relative(name)
            if name in parts or manifest["files"][name] != {
                    "bytes": entry["bytes"], "sha256": entry["sha256"]}:
                raise ValueError("duplicate or unbound original")
            parts[name] = entry["parts"]
    if len(parts) != 6:
        raise ValueError("six original binary files required")
    originals = {"MANIFEST.json": manifest_raw}
    for name, pin in manifest["files"].items():
        rel = relative(name)
        if name in parts:
            chunks = [check((base / relative(part["path"])).read_bytes(), part)
                      for part in parts[name]]
            raw = b"".join(chunks)
        else:
            raw = (base / rel).read_bytes()
        originals[name] = check(raw, pin)
    if len(originals) != TOTAL_FILES or sum(map(len, originals.values())) != TOTAL_BYTES:
        raise ValueError("complete original inventory mismatch")
    output = Path(args.output).absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError("output must be a new directory")
    output.mkdir(parents=False, exist_ok=False)
    for name, raw in sorted(originals.items()):
        target = output / relative(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    print(json.dumps(dict(files=TOTAL_FILES, bytes=TOTAL_BYTES,
                          manifest_sha256=MANIFEST_SHA, output=str(output)), sort_keys=True))


if __name__ == "__main__":
    main()
