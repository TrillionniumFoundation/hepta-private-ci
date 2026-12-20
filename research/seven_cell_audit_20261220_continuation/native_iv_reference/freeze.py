"""Copy the published eight-source reference closure, without making frames."""

import argparse
import ast
import hashlib
import json
from pathlib import Path

NAMES = {
    "reference_iv.py",
    "fraction_oracle.py",
    "fixture_cases.py",
    "verify_reference.py",
    "freeze.py",
    "protocol.json",
    "CONTRACT_ZH.md",
    "README.md",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--publication-commit", required=True)
    args = parser.parse_args()
    if len(args.publication_commit) != 40 or any(
        c not in "0123456789abcdef" for c in args.publication_commit
    ):
        raise ValueError(
            "full published Git commit required; root verifies source readback"
        )
    root = Path(__file__).resolve().parent
    source = {}
    for name in sorted(NAMES):
        path = root / name
        if path.is_symlink():
            raise ValueError("reference sources must be regular owned files")
        raw = path.read_bytes()
        if name.endswith(".py"):
            ast.parse(raw, filename=name)
        source[name] = raw
    args.output.mkdir(parents=True, exist_ok=False)
    target = args.output / "source"
    target.mkdir()
    files = {}
    for name, raw in source.items():
        with (target / name).open("xb") as stream:
            stream.write(raw)
        files[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    manifest = {
        "schema": "hepta.native-iv-w-reference.source.v1",
        "files": files,
        "publication_commit": args.publication_commit,
    }
    encoded = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    with (args.output / "SOURCE_MANIFEST.json").open("xb") as stream:
        stream.write(encoded)
    if any((root / name).read_bytes() != raw for name, raw in source.items()):
        raise RuntimeError("source changed during freeze")
    print(
        json.dumps(
            {
                "source_pin": hashlib.sha256(encoded).hexdigest(),
                "source_files": len(files),
                "fixture_frames_created": 0,
                "native_calls": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
