"""Build a metadata projection from the three locally archived reopen receipts."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import zlib

ARCHIVE = "c254c98d346f29448a805cafd7d944436f87aec7404100c8180a00149fab025c"
RECEIPT = "4ace88ecb8eb100fc5f68c0c888f41a00230b911d4eb263eff170ffe2e628cdf"


def check(ok, what):
    if not ok:
        raise ValueError(what)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def project(file):
    archive = file.read_bytes().strip()
    check(sha(archive) == ARCHIVE, "P230 record")
    reports = json.loads(zlib.decompress(base64.b64decode(archive, validate=True)))
    receipt = reports["receipt.json"].encode()
    check(sha(receipt) == RECEIPT, "P230 receipt")
    info = json.loads(receipt)
    check(len(info["groups"]) == 3 and len(info["parts"]) == 6, "three groups")
    check(info["frame"] == info["assembled"] and info["size"] == 926984, "frame")
    parts = []
    for group, metadata in enumerate(info["groups"]):
        body = reports[f"pair{group}/reopen/run.jsonl"]
        check(sha(body.encode()) == metadata["reopen"]["sha256"], "reopen pin")
        check(metadata["reopen"]["returncode"] == 0, "reopen")
        entries = list(map(json.loads, body.splitlines()))
        check(len(entries) == 4, "pair count")
        for j in range(2):
            i = group * 2 + j
            part, declaration, read = info["parts"][i], entries[j], entries[j + 2]
            check(part["name"] == f"part{i}.bin" and declaration["kind"] == "version", "part")
            check(read["kind"] == "export" and read["verified"] and read["version"] == j + 1, "export")
            check(read["sha256"] == declaration["payload"] == part["pin"], "payload")
            check(read["bytes"] == part["length"] == sum(declaration["sizes"]), "length")
            check(read["manifest"] == declaration["manifest"], "member manifest")
            parts.append(dict(index=i, offset=part["offset"], length=part["length"],
                              sha256=read["sha256"], member=read["manifest"]))
    return dict(receipt=RECEIPT, manifest=info["manifest"], frame=info["frame"],
                size=info["size"], parts=parts)


if __name__ == "__main__":
    print(json.dumps(project(Path(sys.argv[1])), indent=2, sort_keys=True))
