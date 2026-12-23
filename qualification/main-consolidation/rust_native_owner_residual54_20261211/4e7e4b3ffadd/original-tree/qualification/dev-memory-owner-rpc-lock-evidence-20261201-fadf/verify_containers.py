"""Check lossless historical containers and the original fixed artifact bytes."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    containers = json.loads((root / "CONTAINERS.json").read_bytes())
    require(containers["checked"] is True and len(containers["files"]) == 6, "container denominator")
    for row in containers["files"]:
        require(Path(row["path"]).name == row["path"], "container path")
        packed = (root / row["path"]).read_bytes()
        require(identity(packed) == row["gzip"], "gzip identity: " + row["path"])
        require(identity(gzip.decompress(packed)) == row["raw"], "original identity: " + row["path"])
    original = (root / "ORIGINAL.zip").read_bytes()
    require(identity(original) == dict(bytes=802837,
        sha256="c2a8deff446d5a8d96c624bd92c0d8a80c67e5423a9c7f2e45b92819cd4be4ef",
        git_blob="062af204c282ad36c0601e0126988fabe591f89e"), "original ZIP differs")
    print(json.dumps(dict(status="passed", containers=6, zip_bytes=len(original),
                         scope="container identities only; no archive execution")))

if __name__ == "__main__":
    main()
