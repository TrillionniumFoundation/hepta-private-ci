"""Verify lossless containers and restore their original bytes to a new directory."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--root", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
restored = {}
for name in ["CONTAINERS_0.json", "CONTAINERS_1.json", "CONTAINERS_2.json"]:
    document = json.loads((args.root / name).read_bytes())
    for row in document["files"]:
        path = PurePosixPath(row["path"])
        require(len(path.parts) == 1 and path.name.endswith(".gz"), "local container name")
        output = path.name[:-3]
        require(output not in restored, "duplicate restored name")
        packed = (args.root / path).read_bytes()
        require(identity(packed) == row["gzip"], "gzip identity")
        raw = gzip.decompress(packed)
        require(identity(raw) == row["raw"], "original bytes")
        restored[output] = raw
require(len(restored) == 13, "complete lossless container denominator")
provenance = json.loads((args.root / "PROVENANCE.json").read_bytes())
for platform in ["ubuntu", "intel"]:
    row = provenance[platform]
    require(row["path"] == platform + "/ORIGINAL.zip", "original archive path")
    require(identity((args.root / row["path"]).read_bytes()) == row["archive"], "original ZIP identity")
args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
for name, raw in restored.items():
    with (args.output / name).open("xb") as stream:
        stream.write(raw)
print(json.dumps(dict(status="passed", restored=13, archives_verified=2,
                      archive_code_executed=False, native_or_model_executed=False)))
