"""Retain the exact local native source bytes named in a build receipt."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile


def main():
    workspace, build = [Path(path).resolve() for path in sys.argv[1:]]
    receipt = json.loads((build / "BUILD_RECEIPT.json").read_text())
    pins = dict(receipt["source_sha256"])
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    for relative, expected in pins.items():
        if sha(workspace / relative) != expected:
            raise RuntimeError(f"source changed after compilation: {relative}")
    for relative in ("codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml"):
        pins[relative] = sha(workspace / relative)
    archive = build / "SOURCE_SNAPSHOT.tar.gz"
    with archive.open("xb") as stream, tarfile.open(fileobj=stream, mode="w:gz") as output:
        for relative in sorted(pins):
            output.add(workspace / relative, arcname=relative)
    (build / "SOURCE_SNAPSHOT.json").write_text(json.dumps({"archive_sha256": sha(archive),
        "build_receipt_sha256": sha(build / "BUILD_RECEIPT.json"), "source_sha256": pins}, indent=2) + "\n")
    print(json.dumps({"snapshot": str(archive), "sha256": sha(archive), "files": len(pins)}))


if __name__ == "__main__":
    main()
