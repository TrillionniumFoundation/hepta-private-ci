"""Prepare or explicitly replay an extracted action-support archive in a new folder."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--run", action="store_true", help="execute new DP; omitted means preparation only")
    args = parser.parse_args()
    root, work = args.archive_root.resolve(), args.work.resolve()
    manifest = json.loads((root / "MANIFEST.json").read_bytes())
    for relative, expected in manifest["files"].items():
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or identity(path.read_bytes()) != expected:
            raise ValueError("archive identity: " + relative)
    original = (root / "original/PROTOCOL.json").read_bytes()
    source = json.loads(original)
    paths = {old: str((root / rel).resolve()) for old, rel in manifest["original_to_archive"].items()}
    def relocate(value):
        if isinstance(value, str):
            return paths.get(value, value)
        if isinstance(value, dict):
            return {paths.get(key, key): relocate(item) for key, item in value.items()}
        if isinstance(value, list):
            return [relocate(item) for item in value]
        return value
    protocol = relocate(source)
    protocol["output"] = str(work / "new_outputs")
    protocol["event"] += "-portable-replay"
    protocol["original_protocol"] = identity(original)
    work.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(root / "original/analyze.py", work / "analyze.py")
    raw = (json.dumps(protocol, sort_keys=True, indent=2) + "\n").encode()
    (work / "PROTOCOL.json").write_bytes(raw)
    for path, expected in protocol["inputs"].items():
        if identity(Path(path).read_bytes()) != expected:
            raise ValueError("relocated input mismatch: " + path)
    print(json.dumps({"prepared": True, "DP_executed": bool(args.run), "protocol": identity(raw),
                      "work": str(work), "checked_inputs": len(protocol["inputs"])}), flush=True)
    if args.run:
        return subprocess.run([sys.executable, str(work / "analyze.py")], check=False).returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
