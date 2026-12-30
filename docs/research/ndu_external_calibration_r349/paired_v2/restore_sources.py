"""Restore complete historical source and saved input; execute no analysis."""
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys

def verify(body, row):
    if len(body) != row["bytes"] or hashlib.sha256(body).hexdigest() != row["sha256"]:
        raise ValueError("complete original identity")
    return body

def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -I -B restore_sources.py FRESH_DIRECTORY")
    row = json.loads((Path(__file__).resolve().parent /
                      "SOURCE_AND_PEER_COMPLETE_ORIGINAL.json").read_text())
    peer = json.loads(verify(row["content"].encode(), row))
    originals = {}
    for item in peer["files"]:
        body = (base64.b64decode(item["content"], validate=True) if item.get("encoding") == "base64"
                else item["content"].encode())
        originals[item["filename"]] = verify(body, item)
    source = json.loads(originals["SUCCESSOR_BUNDLE.original.json"])
    output = []
    for item in source["files"]:
        relative = PurePosixPath(item["filename"])
        if relative.is_absolute() or ".." in relative.parts or str(relative) != item["filename"]:
            raise ValueError("safe original source path")
        output.append((relative, verify(item["content"].encode(), item)))
    target = Path(sys.argv[1])
    target.mkdir(mode=0o700, parents=False, exist_ok=False)
    for relative, body in output:
        path = target / "source_snapshot" / relative
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(body)
        if path.read_bytes() != body:
            raise OSError("complete restored source readback")
    with (target / "R349_EVIDENCE.original.tar.gz").open("xb") as stream:
        stream.write(originals["R349_EVIDENCE.original.tar.gz"])
    print(json.dumps({"source_files": len(output), "old_archive_restored": True,
                      "analysis_executed": False, "historical_absolute_paths_preserved": True}))

if __name__ == "__main__":
    main()
