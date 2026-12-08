"""Recover only the seven declared public source blobs; verify before reuse."""

import argparse
import hashlib
import json
from pathlib import Path
import urllib.request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name("UPSTREAM.json").read_text())
    for row in manifest["files"]:
        path = args.output / row["path"]
        if path.exists():
            data = path.read_bytes()
        else:
            url = f"https://raw.githubusercontent.com/{manifest['repository']}/{manifest['commit']}/{row['path']}"
            with urllib.request.urlopen(url, timeout=30) as response:
                data = response.read(row["bytes"] + 1)
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if len(data) != row["bytes"] or blob != row["git_blob"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("source differs: " + row["path"])
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as output:
                output.write(data)
        print(row["path"], row["sha256"])


if __name__ == "__main__":
    main()
