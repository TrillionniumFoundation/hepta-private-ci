"""Restore the pinned original compiler plus its supported package-owned resources."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--git-checkout", type=Path)
    mode.add_argument("--source-directory", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pins = json.loads((HERE/"COMPILER_SOURCE_PINS.json").read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    cached = {}
    for target, entry in pins["files"].items():
        source = entry["source_path"]
        if source not in cached:
            data = (subprocess.check_output(["git", "show", pins["commit"]+":"+source], cwd=args.git_checkout)
                    if args.git_checkout else (args.source_directory/source).read_bytes())
            blob = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
            if blob != entry["git_blob"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError("pinned original compiler source differs: "+source)
            cached[source] = data
        path = args.output/target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(cached[source])
    print(json.dumps({"files": len(pins["files"]), "unique_original_sources": len(cached),
                      "output": str(args.output)}))


if __name__ == "__main__":
    main()
