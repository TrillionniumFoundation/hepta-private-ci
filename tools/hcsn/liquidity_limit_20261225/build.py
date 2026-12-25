"""Build an additive zero-liquidity profile without editing frozen source files."""
import argparse
import hashlib
import json
import platform
import subprocess
import tempfile
from pathlib import Path

SOURCES = {
    "native_value_channels_r22_20261102/channels.rs": "27a201185d416642d525d3ded6b8c2bc883d482e",
    "native_value_channels_r22_20261102/dual.rs": "0d1c648ad176a82a524f88f62974f2b10d799290",
    "boundary_channels_20261221/channels.rs": "2a01e9b0de4cf999cf03d5ce9a092c6a67e452a7",
    "boundary_channels_20261221/main.rs": "f2ce8a2175a71399ce6f0656e5988fdf06f2b88a",
}
OLD = "pub const LOWER: [f64; 9] = [0.079, 0.0195, 0.59, 0.265, 6.30, 61.0, 0.15, 0.002, 0.5];"
NEW = "pub const LOWER: [f64; 9] = [0.079, 0.0195, 0.59, 0.265, 6.30, 61.0, 0.15, 0.0, 0.5];"

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rustc", default="rustc")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--frozen-output", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    compiler = subprocess.check_output([args.rustc, "--version", "--verbose"], text=True)
    source_info = {}
    with tempfile.TemporaryDirectory(prefix="hcsn-zero-liquidity-build-") as scratch:
        scratch = Path(scratch)
        for relative, expected_blob in SOURCES.items():
            data = (root / relative).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if blob != expected_blob:
                raise RuntimeError("Frozen source identity changed: " + relative)
            target = scratch / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            source_info[relative] = {"git_blob":blob, "sha256":sha256(data)}
        main_path = scratch / "boundary_channels_20261221/main.rs"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.frozen_output.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([args.rustc, "--edition=2024", "-O", str(main_path), "-o", str(args.frozen_output.resolve())], check=True)
        patched = scratch / "native_value_channels_r22_20261102/channels.rs"
        content = patched.read_text()
        if content.count(OLD) != 1:
            raise RuntimeError("Expected lower-bound declaration is not unique")
        changed = content.replace(OLD, NEW)
        patched.write_text(changed)
        subprocess.run([args.rustc, "--edition=2024", "-O", str(main_path), "-o", str(args.output.resolve())], check=True)
    receipt = {
        "schema":"hepta.hcsn.zero-liquidity.build.v1",
        "compiler":compiler.strip(), "platform":platform.platform(),
        "source_sha256":{k:v["sha256"] for k,v in source_info.items()},
        "source_git_blobs":{k:v["git_blob"] for k,v in source_info.items()},
        "transformation":{"old":OLD,"new":NEW,"matches":1},
        "generated_channels_sha256":sha256(changed.encode()),
        "extended_binary_sha256":sha256(args.output.read_bytes()),
        "frozen_binary_sha256":sha256(args.frozen_output.read_bytes()),
        "build_script_sha256":sha256(Path(__file__).read_bytes()),
        "scope":"same numerical kernels; new physical profile accepts liquidity in [0,0.04]; historical sources remain unchanged",
    }
    args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,indent=2))
if __name__ == "__main__":
    main()
